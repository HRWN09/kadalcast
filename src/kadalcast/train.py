"""Train the probabilistic U-Net.

Usage:
    python -m kadalcast.train --epochs 30 --samples-per-epoch 3000 --seed 42
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch

from kadalcast.config import ARTIFACTS_DIR, MODEL, SPLITS
from kadalcast.features import LEADS, N_CHANNELS, Cube
from kadalcast.models.unet import ProbUNet, hybrid_loss

# Channels that carry SST anomalies (12 history frames + 90-day background mean).
SHIFTABLE = slice(0, 13)


def batches(cube: Cube, idx: np.ndarray, batch_size: int, shift_aug: tuple[float, float] | None = None,
            rng: np.random.Generator | None = None):
    """Yield (x, y, thr) tensors. With ``shift_aug=(lo, hi)``, each sample gets a uniform random offset
    delta ~ U(lo, hi) added to every SST-anomaly input frame *and* to its targets (ocean cells only), while the fixed
    MHW thresholds stay unchanged: "climate-shift augmentation", teaching the model that a persistent warmer
    (or cooler) background shifts future anomalies and therefore heatwave odds."""
    ocean = cube.ocean.astype(np.float32)
    for k in range(0, len(idx), batch_size):
        b = idx[k : k + batch_size]
        x = np.stack([cube.inputs(i) for i in b])
        ys, thrs = zip(*(cube.targets(i) for i in b))
        y = np.stack(ys)
        if shift_aug is not None:
            delta = rng.uniform(*shift_aug, size=len(b)).astype(np.float32)
            delta *= rng.random(len(b)) < 0.8  # leave 20% of samples untouched
            x[:, SHIFTABLE] += delta[:, None, None, None] * ocean
            y += delta[:, None, None, None] * ocean
        yield torch.from_numpy(x), torch.from_numpy(y), torch.from_numpy(np.stack(thrs))


@torch.no_grad()
def evaluate_loss(model, cube, idx, mask, batch_size=16, bce_weight=1.0):
    model.eval()
    tot = np.zeros(3)
    n = 0
    for x, y, thr in batches(cube, idx, batch_size):
        mu, sigma = model(x)
        m = mask.expand(x.shape[0], -1, -1)
        loss, nll, bce = hybrid_loss(mu, sigma, y, thr, m, bce_weight)
        tot += np.array([loss.item(), nll.item(), bce.item()]) * len(x)
        n += len(x)
    return tot / n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=MODEL.epochs)
    ap.add_argument("--samples-per-epoch", type=int, default=3000)
    ap.add_argument("--batch-size", type=int, default=MODEL.batch_size)
    ap.add_argument("--lr", type=float, default=MODEL.lr)
    ap.add_argument("--base", type=int, default=MODEL.base_channels)
    ap.add_argument("--bce-weight", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=MODEL.seed)
    ap.add_argument("--val-stride", type=int, default=3)
    ap.add_argument("--tag", default="unet")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--shift-aug", type=float, nargs=2, default=None, metavar=("LO", "HI"),
                    help="climate-shift augmentation range in degC, e.g. -0.4 1.0")
    ap.add_argument("--pct-start", type=float, default=0.15)
    ap.add_argument("--resume", action="store_true", help="continue from <tag>_state.pt (saved every epoch)")
    ap.add_argument("--init-from", default=None,
                    help="warm-start weights from a best-model checkpoint and fast-forward the LR schedule")
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    torch.set_num_threads(args.threads)

    t0 = time.time()
    cube = Cube.from_files()
    train_idx = cube.valid_issue_indices(SPLITS.train_start, SPLITS.train_end)
    val_idx = cube.valid_issue_indices(SPLITS.val_start, SPLITS.val_end)[:: args.val_stride]
    # Guard against target leakage across the train/val boundary: drop train issues whose targets reach val.
    val_first = val_idx.min()
    train_idx = train_idx[train_idx + max(LEADS) < val_first]
    print(f"data loaded in {time.time()-t0:.0f}s | train issues {len(train_idx)} | val issues {len(val_idx)}", flush=True)

    mask = torch.from_numpy(cube.ocean)[None]
    model = ProbUNet(N_CHANNELS, len(LEADS), base=args.base, dropout=MODEL.dropout)
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=MODEL.weight_decay)
    steps_per_epoch = int(np.ceil(args.samples_per_epoch / args.batch_size))
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=args.epochs * steps_per_epoch,
                                                pct_start=args.pct_start)
    print(f"model params: {n_params/1e6:.2f}M", flush=True)

    rng = np.random.default_rng(args.seed)
    history, best, start_epoch = [], np.inf, 1
    ckpt = ARTIFACTS_DIR / f"{args.tag}.pt"
    state_path = ARTIFACTS_DIR / f"{args.tag}_state.pt"
    hist_path = ARTIFACTS_DIR / f"{args.tag}_history.json"
    if args.resume and state_path.exists():
        st = torch.load(state_path, map_location="cpu", weights_only=False)
        model.load_state_dict(st["model"])
        opt.load_state_dict(st["opt"])
        sched.load_state_dict(st["sched"])
        rng.bit_generator.state = st["rng"]
        torch.set_rng_state(st["torch_rng"])
        history, best, start_epoch = st["history"], st["best"], st["epoch"] + 1
        print(f"resumed from epoch {st['epoch']} (best val {best:.4f})", flush=True)
    elif args.init_from:
        ck = torch.load(args.init_from, map_location="cpu", weights_only=False)
        model.load_state_dict(ck["state_dict"])
        done = int(ck["epoch"])
        for _ in range(done * steps_per_epoch):  # fast-forward one-cycle schedule
            sched.step()
        for _ in range(done):  # keep the epoch sampling stream aligned
            rng.choice(train_idx, size=min(args.samples_per_epoch, len(train_idx)), replace=False)
        best, start_epoch = float(ck["val_loss"]), done + 1
        if hist_path.exists():
            history = [h for h in json.loads(hist_path.read_text(encoding="utf-8")) if h["epoch"] <= done]
        print(f"warm-started from {args.init_from} at epoch {done} (val {best:.4f}); optimizer moments reset",
              flush=True)
    for epoch in range(start_epoch, args.epochs + 1):
        model.train()
        te = time.time()
        sel = rng.choice(train_idx, size=min(args.samples_per_epoch, len(train_idx)), replace=False)
        run = np.zeros(3)
        nb = 0
        for x, y, thr in batches(cube, sel, args.batch_size, args.shift_aug, rng):
            mu, sigma = model(x)
            loss, nll, bce = hybrid_loss(mu, sigma, y, thr, mask.expand(x.shape[0], -1, -1), args.bce_weight)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            run += [loss.item(), nll.item(), bce.item()]
            nb += 1
        tr = run / nb
        va = evaluate_loss(model, cube, val_idx, mask, bce_weight=args.bce_weight)
        rec = {"epoch": epoch, "train_loss": tr[0], "train_nll": tr[1], "train_bce": tr[2], "val_loss": va[0],
               "val_nll": va[1], "val_bce": va[2], "lr": sched.get_last_lr()[0], "sec": time.time() - te}
        history.append(rec)
        flag = ""
        if va[0] < best:
            best = va[0]
            torch.save({"state_dict": model.state_dict(), "base": args.base, "in_ch": N_CHANNELS,
                        "n_leads": len(LEADS), "epoch": epoch, "val_loss": best}, ckpt)
            flag = " *"
        print(f"ep {epoch:02d} train {tr[0]:.4f} (nll {tr[1]:.4f} bce {tr[2]:.4f}) | val {va[0]:.4f} "
              f"(nll {va[1]:.4f} bce {va[2]:.4f}) | {rec['sec']:.0f}s{flag}", flush=True)
        hist_path.write_text(json.dumps(history, indent=1), encoding="utf-8")
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                    "rng": rng.bit_generator.state, "torch_rng": torch.get_rng_state(), "history": history,
                    "best": best, "epoch": epoch}, state_path)

    print(f"best val loss {best:.4f}; total {(time.time()-t0)/60:.1f} min; saved {ckpt}")


if __name__ == "__main__":
    main()
