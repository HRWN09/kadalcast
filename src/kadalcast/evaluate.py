"""Evaluate every model on the held-out 2019-2026 test period and produce the skill figures.

Usage:
    python -m kadalcast.evaluate [--stride 1]
"""
from __future__ import annotations

import argparse
import json
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from kadalcast.config import ARTIFACTS_DIR, REGIONS, SPLITS
from kadalcast.features import LEADS, Cube
from kadalcast.metrics import LeadAccumulator, skill
from kadalcast.models import baselines as bl

EVAL_REGIONS = ["arabian_sea", "karnataka_coast", "kerala_coast", "lakshadweep"]
MODEL_NAMES = {
    "unet": "KadalCast U-Net",
    "unet_noaug": "U-Net (no shift-aug)",
    "unet_aug": "U-Net (shift-aug)",
    "unet_ens": "U-Net ensemble",
    "gbm": "LightGBM",
    "damped_persistence": "Damped persistence",
    "persistence": "Persistence",
    "climatology": "Climatology",
}


def region_masks(cube: Cube) -> dict[str, np.ndarray]:
    lats = np.round(np.arange(0.125, 28, 0.25), 3)
    lons = np.round(np.arange(50.125, 78, 0.25), 3)
    out = {}
    for r in EVAL_REGIONS:
        la0, la1, lo0, lo1 = REGIONS[r]
        m = (lats[:, None] >= la0) & (lats[:, None] <= la1) & (lons[None] >= lo0) & (lons[None] <= lo1)
        out[r] = m & cube.ocean
    return out


def _to_jsonable(d):
    if isinstance(d, dict):
        return {k: _to_jsonable(v) for k, v in d.items()}
    if isinstance(d, np.ndarray):
        return [None if not np.isfinite(x) else round(float(x), 5) for x in d.ravel()] if d.ndim == 1 else None
    if isinstance(d, (np.floating, float)):
        return round(float(d), 5)
    return d


def main() -> None:
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    ap = argparse.ArgumentParser()
    ap.add_argument("--stride", type=int, default=1, help="evaluate every n-th test issue date")
    ap.add_argument("--no-gbm", action="store_true")
    ap.add_argument("--split", choices=["test", "val"], default="test")
    ap.add_argument("--variant", action="append", default=None, metavar="NAME=a.onnx[,b.onnx]",
                    help="U-Net variant(s) to score; default: the deployed model as 'unet'")
    ap.add_argument("--out", default=None, help="metrics JSON name (default metrics.json / metrics_val.json)")
    args = ap.parse_args()
    t0 = time.time()

    cube = Cube.from_files()
    masks = region_masks(cube)
    train_idx = cube.valid_issue_indices(SPLITS.train_start, SPLITS.train_end)
    params_path = ARTIFACTS_DIR / "baselines.npz"
    if params_path.exists():
        params = bl.BaselineParams.load(params_path)
    else:
        params = bl.fit_baselines(cube, train_idx[train_idx + 28 < cube.valid_issue_indices(SPLITS.val_start, SPLITS.val_end).min()])
        params.save(params_path)
    if args.split == "test":
        test_idx = cube.valid_issue_indices(SPLITS.test_start, SPLITS.test_end)[:: args.stride]
    else:
        test_idx = cube.valid_issue_indices(SPLITS.val_start, SPLITS.val_end)[:: args.stride]
    print(f"test issues: {len(test_idx)} ({cube.dates[test_idx[0]].date()}..{cube.dates[test_idx[-1]].date()})",
          flush=True)

    from kadalcast.inference import Forecaster, deployed_members

    if args.variant:
        variants = {}
        for v in args.variant:
            name, paths = v.split("=", 1)
            variants[name] = Forecaster([Path(p) for p in paths.split(",")])
    else:
        members = [p for p in deployed_members() if p.exists()]
        variants = {"unet": Forecaster(members)} if members else {}
    unet = bool(variants)
    primary = "unet" if "unet" in variants else (next(iter(variants)) if variants else None)
    gbm = None
    if not args.no_gbm and (ARTIFACTS_DIR / "gbm").exists():
        import lightgbm as lgb

        from kadalcast.models.gbm import GBM_LEADS, features_for_issue

        gbm = {L: (lgb.Booster(model_file=str(ARTIFACTS_DIR / "gbm" / f"reg_lead{L:02d}.txt")),
                   lgb.Booster(model_file=str(ARTIFACTS_DIR / "gbm" / f"clf_lead{L:02d}.txt")),
                   float((ARTIFACTS_DIR / "gbm" / f"reg_lead{L:02d}_sigma.txt").read_text(encoding="utf-8")))
               for L in GBM_LEADS}
        gbm_li = [LEADS.index(L) for L in GBM_LEADS]

    shape = cube.land.shape
    models = ["climatology", "persistence", "damped_persistence"] + list(variants) + (["gbm"] if gbm else [])
    acc = {m: {r: LeadAccumulator(len(GBM_LEADS) if m == "gbm" else len(LEADS), shape, masks[r]) for r in EVAL_REGIONS}
           for m in models}
    ocean_cells = np.flatnonzero(cube.ocean.ravel())

    # Regional time series for the Karnataka shelf (observed vs forecast fraction in MHW conditions)
    kmask = masks["karnataka_coast"]
    ts_rows = []

    B = 16
    for k in range(0, len(test_idx), B):
        batch = test_idx[k : k + B]
        if unet:
            x = np.stack([cube.inputs(i) for i in batch])
            member_out = {name: f.predict_members(x) for name, f in variants.items()}
        for bi, i in enumerate(batch):
            y, thr = cube.targets(i)
            row = {"issue": str(cube.dates[i].date())}
            for m in ["climatology", "persistence", "damped_persistence"]:
                mu, sg, pr = bl.predict(m, cube, i, params)
                for r in EVAL_REGIONS:
                    acc[m][r].update(y, thr, mu, sg, pr)
            for name, (mus, sgs) in (member_out.items() if unet else []):
                mus_i, sgs_i = mus[:, bi], sgs[:, bi]
                mu_i, sg_i = Forecaster.mixture(mus_i, sgs_i)
                p_u = Forecaster.mixture_exceed(mus_i, sgs_i, thr)
                for r in EVAL_REGIONS:
                    acc[name][r].update(y, thr, mu_i, sg_i, p_u)
                if name == primary:
                    for L in (7, 14, 28):
                        li = LEADS.index(L)
                        row[f"obs_frac_L{L}"] = float((y[li][kmask] > thr[li][kmask]).mean())
                        row[f"unet_prob_L{L}"] = float(p_u[li][kmask].mean())
                        row[f"obs_ssta_L{L}"] = float(y[li][kmask].mean())
                        row[f"unet_mu_L{L}"] = float(mu_i[li][kmask].mean())
            if gbm:
                mu_g = np.zeros((len(GBM_LEADS),) + shape, np.float32)
                pr_g = np.zeros_like(mu_g)
                sg_g = np.zeros_like(mu_g)
                for j, L in enumerate(GBM_LEADS):
                    X = features_for_issue(cube, i, L, ocean_cells)
                    reg, clf, sd = gbm[L]
                    mu_g[j].ravel()[ocean_cells] = reg.predict(X, num_threads=4)
                    pr_g[j].ravel()[ocean_cells] = clf.predict(X, num_threads=4)
                    sg_g[j] = sd
                for r in EVAL_REGIONS:
                    acc["gbm"][r].update(y[gbm_li], thr[gbm_li], mu_g, sg_g, pr_g)
            ts_rows.append(row)
        if (k // B) % 20 == 0:
            print(f"  {k + len(batch)}/{len(test_idx)} issues ({time.time()-t0:.0f}s)", flush=True)

    # ---------------- collect ----------------
    results = {"split": args.split, "test_period": [str(cube.dates[test_idx[0]].date()), str(cube.dates[test_idx[-1]].date())],
               "n_issues": len(test_idx), "leads": list(LEADS), "models": {}}
    if gbm:
        results["gbm_leads"] = list(GBM_LEADS)
    raw = {}
    for m in models:
        results["models"][m] = {}
        raw[m] = {}
        for r in EVAL_REGIONS:
            res = acc[m][r].results()
            raw[m][r] = res
            results["models"][m][r] = _to_jsonable({k: v for k, v in res.items()
                                                    if k not in ("acc_map", "rel_forecast", "rel_observed", "rel_count")})
    # Skill scores relative to references, aligned by lead
    for m in models:
        for r in EVAL_REGIONS:
            res = raw[m][r]
            li = gbm_li if m == "gbm" else list(range(len(LEADS)))
            ref_p = raw["persistence"][r]
            ref_c = raw["climatology"][r]
            ref_d = raw["damped_persistence"][r]
            out = results["models"][m][r]
            out["mse_skill_vs_persistence"] = _to_jsonable(skill(res["rmse"] ** 2, ref_p["rmse"][li] ** 2))
            out["mse_skill_vs_damped"] = _to_jsonable(skill(res["rmse"] ** 2, ref_d["rmse"][li] ** 2))
            if "brier" in res:
                out["bss_vs_climatology"] = _to_jsonable(skill(res["brier"], ref_c["brier"][li]))
                out["bss_vs_damped"] = _to_jsonable(skill(res["brier"], ref_d["brier"][li]))
            if "crps" in res and "crps" in ref_d:
                out["crpss_vs_damped"] = _to_jsonable(skill(res["crps"], ref_d["crps"][li]))
                out["crpss_vs_climatology"] = _to_jsonable(skill(res["crps"], ref_c["crps"][li]))
    out_name = args.out or ("metrics.json" if args.split == "test" else "metrics_val.json")
    (ARTIFACTS_DIR / out_name).write_text(json.dumps(results, indent=1), encoding="utf-8")
    if args.split == "val":
        print(f"evaluation done in {(time.time()-t0)/60:.1f} min -> {out_name}")
        summary_table(results, write=False)
        return
    pd.DataFrame(ts_rows).to_csv(ARTIFACTS_DIR / "karnataka_test_timeseries.csv", index=False)
    np.savez_compressed(ARTIFACTS_DIR / "eval_maps.npz",
                        **{f"{m}_acc_map": raw[m]["arabian_sea"]["acc_map"] for m in models},
                        **{f"{m}_rel_forecast": raw[m]["arabian_sea"]["rel_forecast"] for m in models
                           if "rel_forecast" in raw[m]["arabian_sea"]},
                        **{f"{m}_rel_observed": raw[m]["arabian_sea"]["rel_observed"] for m in models
                           if "rel_observed" in raw[m]["arabian_sea"]},
                        **{f"{m}_rel_count": raw[m]["arabian_sea"]["rel_count"] for m in models
                           if "rel_count" in raw[m]["arabian_sea"]},
                        ocean=cube.ocean)
    print(f"evaluation done in {(time.time()-t0)/60:.1f} min")
    summary_table(results)


def summary_table(results: dict, write: bool = True) -> pd.DataFrame:
    rows = []
    for m, regs in results["models"].items():
        leads = results.get("gbm_leads") if m == "gbm" else results["leads"]
        for r in ("arabian_sea", "karnataka_coast"):
            d = regs[r]
            for L in (1, 7, 14, 28):
                if L not in leads:
                    continue
                j = leads.index(L)
                rows.append({"model": MODEL_NAMES[m], "region": r, "lead": L, "rmse": d["rmse"][j], "acc": d["acc"][j],
                             "bss_clim": d.get("bss_vs_climatology", [None] * 99)[j],
                             "auc": d.get("auc", [None] * 99)[j], "crps": d.get("crps", [None] * 99)[j]})
    df = pd.DataFrame(rows)
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(df.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    if write:
        df.to_csv(ARTIFACTS_DIR / "metrics_summary.csv", index=False)
    return df


if __name__ == "__main__":
    main()
