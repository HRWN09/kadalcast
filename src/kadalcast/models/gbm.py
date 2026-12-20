"""LightGBM per-cell benchmark: one regressor (anomaly) + one classifier (MHW exceedance) per lead.

Usage:
    python -m kadalcast.models.gbm --leads 1 3 7 14 21 28
"""
from __future__ import annotations

import argparse
import time

import lightgbm as lgb
import numpy as np
from scipy.ndimage import uniform_filter

from kadalcast.config import ARTIFACTS_DIR, SPLITS
from kadalcast.features import HISTORY, Cube

GBM_LEADS = (1, 3, 7, 14, 21, 28)
FEATURES = (
    [f"ssta_m{o}" for o in HISTORY]
    + ["ssta_bg90", "nbr3", "nbr9", "domain_mean", "thr_target", "clim_now", "doy_sin", "doy_cos",
       "nino34", "nino34_30d", "dmi", "dmi_30d", "lat", "lon"]
)


def _filtered(a: np.ndarray, size: int, ocean: np.ndarray) -> np.ndarray:
    """Ocean-only neighbourhood mean (land excluded from the average)."""
    num = uniform_filter(np.where(ocean, a, 0.0), size=size, mode="nearest")
    den = uniform_filter(ocean.astype(np.float32), size=size, mode="nearest")
    return num / np.maximum(den, 1e-6)


def features_for_issue(cube: Cube, i: int, lead: int, cells: np.ndarray) -> np.ndarray:
    """(n_cells, n_features) feature matrix for issue index i. `cells` = flat ocean-cell indices."""
    hist = cube.ssta0[[i - o for o in HISTORY]].reshape(len(HISTORY), -1)[:, cells].T
    now = cube.ssta0[i]
    nbr3 = _filtered(now, 3, cube.ocean).ravel()[cells]
    nbr9 = _filtered(now, 9, cube.ocean).ravel()[cells]
    dom = np.full(len(cells), now[cube.ocean].mean(), np.float32)
    d_now = cube.doy[i]
    d_tgt = (d_now + lead) % 366
    thr_t = cube.thr_anom[d_tgt].ravel()[cells]
    clim_now = cube.clim_norm[d_now].ravel()[cells]
    ang = 2 * np.pi * d_now / 366
    scal = np.array([np.sin(ang), np.cos(ang), cube.nino34[i], cube.nino30[i], cube.dmi[i], cube.dmi30[i]],
                    np.float32)
    lat = cube.static[0].ravel()[cells]
    lon = cube.static[1].ravel()[cells]
    bg = cube.ssta_bg[i].ravel()[cells]
    return np.column_stack([hist, bg, nbr3, nbr9, dom, thr_t, clim_now, np.broadcast_to(scal, (len(cells), 6)),
                            lat, lon]).astype(np.float32)


def build_training(cube: Cube, issue_idx: np.ndarray, lead: int, cells_per_issue: int, rng) -> tuple:
    ocean_cells = np.flatnonzero(cube.ocean.ravel())
    X, y, thr = [], [], []
    for i in issue_idx:
        cells = rng.choice(ocean_cells, size=cells_per_issue, replace=False)
        X.append(features_for_issue(cube, i, lead, cells))
        y.append(cube.ssta0[i + lead].ravel()[cells])
        thr.append(cube.thr_anom[cube.doy[i + lead]].ravel()[cells])
    return np.concatenate(X), np.concatenate(y), np.concatenate(thr)


PARAMS = dict(learning_rate=0.05, num_leaves=63, min_data_in_leaf=200, feature_fraction=0.8, bagging_fraction=0.8,
              bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=4)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--leads", type=int, nargs="+", default=list(GBM_LEADS))
    ap.add_argument("--train-stride", type=int, default=3)
    ap.add_argument("--cells-per-issue", type=int, default=250)
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()
    PARAMS["num_threads"] = args.threads

    t0 = time.time()
    cube = Cube.from_files()
    rng = np.random.default_rng(0)
    val_idx_all = cube.valid_issue_indices(SPLITS.val_start, SPLITS.val_end)
    tr_idx = cube.valid_issue_indices(SPLITS.train_start, SPLITS.train_end)
    tr_idx = tr_idx[tr_idx + 28 < val_idx_all.min()][:: args.train_stride]
    va_idx = val_idx_all[::7]
    out_dir = ARTIFACTS_DIR / "gbm"
    out_dir.mkdir(parents=True, exist_ok=True)
    for lead in args.leads:
        Xtr, ytr, thrtr = build_training(cube, tr_idx, lead, args.cells_per_issue, rng)
        Xva, yva, thrva = build_training(cube, va_idx, lead, 1000, rng)
        print(f"lead {lead}: train {Xtr.shape}, val {Xva.shape} ({time.time()-t0:.0f}s)", flush=True)
        dtr = lgb.Dataset(Xtr, ytr, feature_name=FEATURES)
        dva = lgb.Dataset(Xva, yva, reference=dtr)
        reg = lgb.train({**PARAMS, "objective": "regression"}, dtr, 2000, valid_sets=[dva],
                        callbacks=[lgb.early_stopping(100, verbose=False)])
        ctr = lgb.Dataset(Xtr, (ytr > thrtr).astype(np.float32), feature_name=FEATURES)
        cva = lgb.Dataset(Xva, (yva > thrva).astype(np.float32), reference=ctr)
        clf = lgb.train({**PARAMS, "objective": "binary"}, ctr, 2000, valid_sets=[cva],
                        callbacks=[lgb.early_stopping(100, verbose=False)])
        resid_sd = float(np.std(yva - reg.predict(Xva, num_threads=args.threads)))
        reg.save_model(out_dir / f"reg_lead{lead:02d}.txt")
        clf.save_model(out_dir / f"clf_lead{lead:02d}.txt")
        (out_dir / f"reg_lead{lead:02d}_sigma.txt").write_text(str(resid_sd), encoding="utf-8")
        print(f"  reg iters {reg.best_iteration}, clf iters {clf.best_iteration}, val resid sd {resid_sd:.3f}",
              flush=True)
    print(f"done in {(time.time()-t0)/60:.1f} min")


if __name__ == "__main__":
    main()
