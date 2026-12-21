"""Data export for the WebGL showcase (site/data/): compact JSON + PNG texture atlases.

Atlases hold 29 tiles of 112 x 112 cells in a 6 x 5 grid (672 x 560 px, north up):
tile 0 = today (observed), tiles 1..28 = forecast days 1..28.
* prob.png  : P(heatwave conditions) x 255 (tile 0: 255 where a Hobday heatwave is under way today)
* anom.png  : SST anomaly, byte = 128 + 40 x degC (about -3.2 .. +3.2 degC)
* mask.png  : 255 ocean, 0 land (112 x 112)
PNG keeps the download small (GitHub Pages does not compress binary files) and loads straight into the GPU.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from kadalcast.config import ARTIFACTS_DIR, REGIONS, SITE_INFO

COLS, ROWS, N = 6, 5, 112
REGION_LABELS = {"arabian_sea": "Arabian Sea", "karnataka_coast": "Karnataka shelf", "kerala_coast": "Kerala coast",
                 "north_arabian_sea": "North Arabian Sea", "lakshadweep": "Lakshadweep"}


def _atlas(tiles: list[np.ndarray]) -> np.ndarray:
    out = np.zeros((ROWS * N, COLS * N), np.uint8)
    for k, t in enumerate(tiles):
        r, c = divmod(k, COLS)
        out[r * N:(r + 1) * N, c * N:(c + 1) * N] = t[::-1]  # north up
    return out


def _png(arr: np.ndarray, path: Path) -> None:
    from PIL import Image

    Image.fromarray(arr, mode="L").save(path, optimize=True)


def _r(v, n=3):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


def export(forecast_dir: Path, out_dir: Path) -> dict:
    d = out_dir / "data"
    d.mkdir(parents=True, exist_ok=True)
    meta = json.loads((forecast_dir / "latest.json").read_text(encoding="utf-8"))
    with np.load(forecast_dir / "latest_grids.npz") as z:
        g = {k: z[k] for k in z.files}
    land = g["land"].astype(bool)
    p = np.nan_to_num(g["p_mhw"].astype(np.float32), nan=0.0)
    mu = np.nan_to_num(g["mu"].astype(np.float32), nan=0.0)
    now_anom = np.nan_to_num(g["ssta_now"].astype(np.float32), nan=0.0)
    now_p = (g["cat_now"] > 0).astype(np.float32)
    prob_tiles = [now_p] + [p[k] for k in range(p.shape[0])]
    anom_tiles = [now_anom] + [mu[k] for k in range(mu.shape[0])]
    q = lambda a: np.where(land, 0, np.clip(np.round(a * 255), 0, 255)).astype(np.uint8)  # noqa: E731
    qa = lambda a: np.where(land, 128, np.clip(np.round(a * 40) + 128, 0, 255)).astype(np.uint8)  # noqa: E731
    _png(_atlas([q(t) for t in prob_tiles]), d / "prob.png")
    _png(_atlas([qa(t) for t in anom_tiles]), d / "anom.png")
    _png(np.where(land, 0, 255).astype(np.uint8)[::-1], d / "mask.png")

    pct = lambda a: [int(round(100 * v)) for v in a]  # noqa: E731
    sites = []
    for sid, (name, kn, state, _la, _lo) in SITE_INFO.items():
        s = meta["sites"].get(sid)
        if not s:
            continue
        sites.append({"id": sid, "name": name, "kn": kn, "state": state, "lat": s["lat"], "lon": s["lon"],
                      "sst": s["now_sst"], "anom": s["now_ssta"], "thr": s["now_threshold_sst"],
                      "level": s.get("now_level", "none"), "category": s["now_category"],
                      "p": pct(s["prob_mhw"]), "pa": pct(s.get("prob_alert", [0] * 28)),
                      "pw": pct(s.get("prob_warning", [0] * 28)), "exp": [round(v, 1) for v in s["expected_sst"]],
                      "lo": [round(v, 1) for v in s["sst_p10"]], "hi": [round(v, 1) for v in s["sst_p90"]],
                      "thrs": [round(v, 1) for v in s["threshold_sst"]], "clim": [round(v, 1) for v in s["climatology_sst"]],
                      "bulletin": meta.get("bulletins", {}).get(sid, {})})
    regions = [{"id": k, "label": REGION_LABELS.get(k, k), "bounds": REGIONS[k],
                "now": v["now_fraction_in_mhw"], "anom": v["now_mean_ssta"], "p": pct(v["mean_prob_mhw"]),
                "area50": pct(v["area_frac_prob_gt_50"])} for k, v in meta["regions"].items()]
    forecast = {"issued": meta["issued"], "generated": meta.get("generated_utc"), "window": meta.get("data_window"),
                "status": meta.get("status"), "age": meta.get("data_age_days"), "targets": meta["target_dates"],
                "indices": meta.get("climate_indices_now"), "model": meta.get("model"), "calibrated": meta.get("calibrated"),
                "levels": meta.get("levels_degc_above_threshold"),
                "grid": {"cols": COLS, "rows": ROWS, "n": N, "lat0": float(g["lats"][0]), "lon0": float(g["lons"][0]),
                         "step": 0.25, "anom_scale": 40, "anom_offset": 128},
                "sites": sites, "regions": regions}
    (d / "forecast.json").write_text(json.dumps(forecast, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---------------- history ----------------
    hist: dict = {}
    summ_p = ARTIFACTS_DIR / "analysis_summary.json"
    if summ_p.exists():
        a = json.loads(summ_p.read_text(encoding="utf-8"))
        hist = {"annual": {k: {"years": list(map(int, v)), "days": list(v.values())} for k, v in a["annual_mhw_days"].items()},
                "karnataka": {"early": a["karnataka_coast_mean_days_1982_1991"], "late": a["karnataka_coast_mean_days_2017_2026"],
                              "trend": a["karnataka_coast_trend_days_per_decade"], "events_early": a["karnataka_events_1982_2003"],
                              "events_late": a["karnataka_events_2004_2026"]},
                "arabian_sea": {"early": a["arabian_sea_mean_days_1982_1991"], "late": a["arabian_sea_mean_days_2017_2026"],
                                "trend": a["arabian_sea_trend_days_per_decade"]},
                "data": [a["data_start"], a["data_end"]]}
    ser_p = ARTIFACTS_DIR / "events" / "karnataka_coast_series.npz"
    if ser_p.exists():
        from kadalcast.mhw.climatology import doy366
        from kadalcast.mhw.detect import category, mhw_mask_1d

        with np.load(ser_p) as z:
            dates = pd.DatetimeIndex(z["dates"])
            s, c, t = z["sst"], z["clim"], z["thresh"]
        di = doy366(dates) - 1
        cat = np.where(mhw_mask_1d(s > t[di]), np.maximum(category(s, c[di], t[di]), 1), 0)
        years = sorted(set(dates.year))
        rows = []
        for y in years:
            row = ["."] * 366
            sel = np.flatnonzero(dates.year == y)
            for i in sel:
                row[di[i]] = str(int(cat[i]))
            rows.append("".join(row))
        hist["calendar"] = {"years": years, "rows": rows,
                            "legend": {"0": "none", "1": "moderate", "2": "strong", "3": "severe", "4": "extreme"}}
    ev_p = ARTIFACTS_DIR / "events" / "karnataka_coast_events.csv"
    if ev_p.exists():
        ev = pd.read_csv(ev_p).sort_values("cumulative_intensity_cdays", ascending=False).head(6)
        hist["top_events"] = ev[["start", "end", "duration_days", "max_intensity_c", "category"]].to_dict(orient="records")
    (d / "history.json").write_text(json.dumps(hist, separators=(",", ":")), encoding="utf-8")

    # ---------------- skill ----------------
    skill: dict = {}
    met_p = ARTIFACTS_DIR / "metrics.json"
    if met_p.exists():
        m = json.loads(met_p.read_text(encoding="utf-8"))
        models = {}
        for key in ("unet", "gbm", "damped_persistence", "persistence", "climatology"):
            if key not in m["models"]:
                continue
            leads = m["gbm_leads"] if key == "gbm" else m["leads"]
            r = {}
            for reg in ("arabian_sea", "karnataka_coast"):
                x = m["models"][key][reg]
                r[reg] = {k: [_r(v) for v in x[k]] for k in ("rmse", "bss_vs_climatology", "auc", "acc") if x.get(k)}
            models[key] = {"leads": leads, **r}
        skill = {"period": m["test_period"], "n_issues": m["n_issues"], "models": models}
    diag_p = ARTIFACTS_DIR / "diagnostics.json"
    if diag_p.exists():
        dg = json.loads(diag_p.read_text(encoding="utf-8"))
        on = dg["onsets_karnataka"]
        skill["audit"] = {
            "by_month_d14": {k: [r[1] for r in v] for k, v in dg["bss_by_target_month"].items() if k != "leads"},
            "by_year_d14": {"years": dg["bss_by_year"]["years"],
                            **{k: [r[1] for r in v] for k, v in dg["bss_by_year"].items() if k not in ("years", "leads")}},
            "onsets": {"n": on["n_onsets"], "auc7": on["unet_cal_L7"]["onset_vs_quiet_auc"],
                       "auc7_persistence": on["persistence_L7"]["onset_vs_quiet_auc"],
                       "hit30_7": on["unet_cal_L7"]["p30"]["onset_hit_rate"], "far30_7": on["unet_cal_L7"]["p30"]["false_alarm_ratio"],
                       "hit50_7": on["unet_cal_L7"]["p50"]["onset_hit_rate"]},
            "calibration_pct": {k: dg["calibration"][k]["mean_brier_change_pct"] for k in ("arabian_sea", "karnataka_coast")},
            "cells_positive": dg["bss_map_lead14_summary"]["share_ocean_cells_positive"],
            "importance": {k: v for k, v in dg["permutation_importance_pct_brier_increase"].items() if k not in ("n_issues",)},
        }
    (d / "skill.json").write_text(json.dumps(skill, separators=(",", ":")), encoding="utf-8")
    return {"files": sorted(p.name for p in d.iterdir()), "bytes": sum(p.stat().st_size for p in d.iterdir())}
