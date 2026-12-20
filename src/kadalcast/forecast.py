"""Operational forecast: fetch the latest NOAA OISST days, run the model, publish a 4-week MHW outlook.

Needs only numpy/requests/netCDF4/onnxruntime/matplotlib (no PyTorch) so it runs in GitHub Actions.

Usage:
    python -m kadalcast.forecast --out forecast_out
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from kadalcast import daycache
from kadalcast.config import LEVELS, REGIONS, ROOT, SITE_INFO
from kadalcast.data.build import INDEX_CLIM_PATH, load_climatology
from kadalcast.data.oisst import fetch_day, list_keys
from kadalcast.features import LEADS, Cube
from kadalcast.inference import Forecaster
from kadalcast.mhw.climatology import doy366
from kadalcast.mhw.detect import CATEGORY_NAMES, category, mhw_mask

WINDOW_DAYS = 90
DEFAULT_OUT = ROOT / "forecast_out"


def latest_keys(n_days: int = WINDOW_DAYS) -> dict[str, str]:
    """(Kept for ad-hoc use.) Keys of the newest ``n_days`` OISST files."""
    today = date.today()
    keys: dict[str, str] = {}
    for y in (today.year - 1, today.year):
        keys.update(list_keys(y))
    days = sorted(keys)[-n_days:]
    return {d: keys[d] for d in days}


def fetch_window(keys: dict[str, str], workers: int = 16):
    days = sorted(keys)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(lambda d: fetch_day(keys[d]), days))
    dates = pd.DatetimeIndex([pd.Timestamp(d) for d in days])
    sst = np.stack([r[0] for r in res]).astype(np.float32)
    raw_idx = {k: np.array([r[1][k] for r in res]) for k in res[0][1]}
    return dates, sst, raw_idx


def index_anoms(dates: pd.DatetimeIndex, raw_idx: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    tab = json.loads(Path(INDEX_CLIM_PATH).read_text(encoding="utf-8"))["daily_climatology"]
    d = doy366(dates) - 1
    a = {k: raw_idx[k] - np.asarray(tab[k])[d] for k in raw_idx}
    return a["nino34"].astype(np.float32), (a["iod_west"] - a["iod_east"]).astype(np.float32)


FRESH_MAX_AGE_DAYS = 3  # NOAA preliminary fields normally lag 1-2 days


def status_for_age(age: int, report: dict | None) -> dict:
    if age <= FRESH_MAX_AGE_DAYS:
        return {"state": "fresh", "reason": None}
    why = "no network" if report and not report.get("network_ok", True) else "newer satellite days not yet available"
    return {"state": "stale", "reason": f"latest satellite day is {age} days old ({why})"}


def now_level(excess: float) -> str:
    """INCOIS-style level of an observed value, given degC above the 90th-percentile threshold."""
    if not np.isfinite(excess) or excess <= LEVELS["watch"]:
        return "none"
    if excess > LEVELS["warning"]:
        return "warning"
    return "alert" if excess > LEVELS["alert"] else "watch"


def nearest_cell(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray, ocean: np.ndarray) -> tuple[int, int]:
    """Nearest *ocean* cell to a point (sites near the coast fall on land cells otherwise)."""
    la, lo = np.meshgrid(lats, lons, indexing="ij")
    d2 = (la - lat) ** 2 + ((lo - lon) * np.cos(np.deg2rad(lat))) ** 2
    d2 = np.where(ocean, d2, np.inf)
    k = int(np.argmin(d2))
    return k // len(lons), k % len(lons)


def _mark_stale(out_dir: Path, reason: str, report: dict | None) -> dict:
    """Keep serving the previous forecast, flagged as stale, when no new window can be built."""
    prev = out_dir / "latest.json"
    if not prev.exists():
        raise daycache.InsufficientData(f"{reason}; and no previous forecast to fall back to")
    meta = json.loads(prev.read_text(encoding="utf-8"))
    meta["status"] = {"state": "stale", "reason": reason,
                      "checked_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M")}
    meta["data_age_days"] = daycache.age_days(meta["issued"])
    meta["connectivity"] = report
    prev.write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    return meta


def run(out_dir: Path = DEFAULT_OUT, sst_window=None, make_plots: bool = True, offline: bool = False) -> dict:
    """Issue a forecast. Network problems never crash the run:

    * normally: sync the local day cache (only missing days are downloaded) and forecast from it;
    * ``offline=True`` or no network: forecast from whatever the cache holds (flagged with its data age);
    * cache too thin: keep the previous forecast and mark it ``stale``.
    """
    t0 = time.time()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    clim = load_climatology()
    lats, lons, land = clim["lats"], clim["lons"], clim["land"]
    ocean = ~land

    if sst_window is None:
        rep = daycache.SyncReport(network_ok=False, errors=["offline mode"]) if offline else daycache.sync()
        report = rep.as_dict()
        try:
            dates, sst, raw_idx, window_info = daycache.assemble_window()
        except daycache.InsufficientData as e:
            return _mark_stale(out_dir, str(e), report)
    else:  # injected data (tests / offline replays)
        dates, sst, raw_idx = sst_window
        report, window_info = None, {"interpolated_days": 0, "preliminary_days": 0}
    nino, dmi = index_anoms(dates, raw_idx)
    d = doy366(dates) - 1
    ssta = (sst - clim["clim"][d]).astype(np.float32)
    ssta[:, land] = np.nan
    cube = Cube(dates=dates, ssta=ssta, clim=clim["clim"], thresh=clim["thresh"], land=land, nino34=nino, dmi=dmi)
    i = len(dates) - 1
    x = cube.inputs(i)[None]
    fc = Forecaster()  # deployed ensemble members
    mus, sgs = fc.predict_members(x)
    mus, sgs = mus[:, 0], sgs[:, 0]
    mu, sigma = Forecaster.mixture(mus, sgs)

    issue = dates[i]
    tgt_dates = [issue + pd.Timedelta(days=L) for L in LEADS]
    tgt_doy = doy366(pd.DatetimeIndex(tgt_dates)) - 1
    thr_anom = cube.thr_anom[tgt_doy]
    p_mhw = Forecaster.mixture_exceed(mus, sgs, thr_anom)  # P(SST > 90th-pct threshold)
    p_strong = Forecaster.mixture_exceed(mus, sgs, 2 * thr_anom)  # P(Strong or worse, Hobday 2018)
    # INCOIS-style levels: Watch = above threshold, Alert = +0.5 degC above it, Warning = +1 degC above it.
    p_level = {name: Forecaster.mixture_exceed(mus, sgs, thr_anom + off) for name, off in LEVELS.items()}
    # Isotonic recalibration of P(heatwave), fitted on 2015-2018 validation years (kadalcast.diagnostics);
    # applied only if it improved Brier scores on the untouched test years. Higher levels are kept consistent:
    # P(Warning) <= P(Alert) <= P(heatwave).
    from kadalcast.diagnostics import apply_calibration, load_calibration

    cal = load_calibration()
    if cal is not None:
        p_mhw = apply_calibration(p_mhw, cal).astype(np.float32)
    p_level["watch"] = p_mhw
    p_level["alert"] = np.minimum(p_level["alert"], p_mhw)
    p_level["warning"] = np.minimum(p_level["warning"], p_level["alert"])
    p_strong = np.minimum(p_strong, p_mhw)
    for a in (mu, sigma, p_mhw, p_strong, *p_level.values()):
        a[:, land] = np.nan

    # Current observed state (Hobday events within the window)
    exceed = sst > clim["thresh"][d]
    in_ev = mhw_mask(exceed)
    cat_now = np.where(in_ev[-1], np.maximum(category(sst[-1], clim["clim"][d[-1]], clim["thresh"][d[-1]]), 1), 0)
    cat_now[land] = 0

    def region_mask(name):
        la0, la1, lo0, lo1 = REGIONS[name]
        m = (lats[:, None] >= la0) & (lats[:, None] <= la1) & (lons[None] >= lo0) & (lons[None] <= lo1)
        return m & ocean

    regions = {}
    for name in REGIONS:
        m = region_mask(name)
        regions[name] = {
            "now_fraction_in_mhw": round(float((cat_now[m] > 0).mean()), 3),
            "now_mean_ssta": round(float(np.nanmean(ssta[-1][m])), 3),
            "now_max_category": CATEGORY_NAMES[int(cat_now[m].max())],
            "mean_prob_mhw": [round(float(np.nanmean(p_mhw[k][m])), 3) for k in range(len(LEADS))],
            "area_frac_prob_gt_50": [round(float((p_mhw[k][m] > 0.5).mean()), 3) for k in range(len(LEADS))],
            "mean_ssta_forecast": [round(float(np.nanmean(mu[k][m])), 3) for k in range(len(LEADS))],
        }
    sites = {}
    for sid, (name, name_kn, state, la, lo) in SITE_INFO.items():
        r, c = nearest_cell(la, lo, lats, lons, ocean)
        thr_sst = clim["thresh"][tgt_doy, r, c]
        clim_sst = clim["clim"][tgt_doy, r, c]
        sites[sid] = {
            "name": name, "name_kn": name_kn, "state": state,
            "lat": float(lats[r]), "lon": float(lons[c]),
            "now_sst": round(float(sst[-1, r, c]), 2), "now_ssta": round(float(ssta[-1, r, c]), 2),
            "now_threshold_sst": round(float(clim["thresh"][d[-1], r, c]), 2),
            "now_category": CATEGORY_NAMES[int(cat_now[r, c])],
            "observed_ssta_last30": [round(float(v), 3) for v in ssta[-30:, r, c]],
            "expected_sst": [round(float(v), 2) for v in clim_sst + mu[:, r, c]],
            "sst_p10": [round(float(v), 2) for v in clim_sst + mu[:, r, c] - 1.2816 * sigma[:, r, c]],
            "sst_p90": [round(float(v), 2) for v in clim_sst + mu[:, r, c] + 1.2816 * sigma[:, r, c]],
            "threshold_sst": [round(float(v), 2) for v in thr_sst],
            "climatology_sst": [round(float(v), 2) for v in clim_sst],
            "prob_mhw": [round(float(v), 3) for v in p_mhw[:, r, c]],
            "prob_strong": [round(float(v), 3) for v in p_strong[:, r, c]],
            "prob_alert": [round(float(v), 3) for v in p_level["alert"][:, r, c]],
            "prob_warning": [round(float(v), 3) for v in p_level["warning"][:, r, c]],
            "now_level": now_level(float(sst[-1, r, c] - clim["thresh"][d[-1], r, c])),
        }

    meta = {
        "issued": str(issue.date()),
        "generated_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M"),
        "data_window": [str(dates[0].date()), str(issue.date())],
        "preliminary_days_used": int(window_info.get("preliminary_days", 0)),
        "interpolated_days": int(window_info.get("interpolated_days", 0)),
        "status": status_for_age(daycache.age_days(str(issue.date())), report),
        "data_age_days": daycache.age_days(str(issue.date())),
        "connectivity": report,
        "levels_degc_above_threshold": LEVELS,
        "calibrated": cal is not None,
        "leads": list(LEADS),
        "target_dates": [str(t.date()) for t in tgt_dates],
        "model": f"KadalCast probabilistic U-Net ensemble ({len(fc.paths)} members, ONNX)",
        "climate_indices_now": {"nino34_anom": round(float(nino[-1]), 3), "dmi": round(float(dmi[-1]), 3)},
        "regions": regions,
        "sites": sites,
        "runtime_sec": None,
    }
    np.savez_compressed(out_dir / "latest_grids.npz", mu=mu.astype(np.float16), sigma=sigma.astype(np.float16),
                        p_mhw=p_mhw.astype(np.float16), p_strong=p_strong.astype(np.float16),
                        ssta_now=ssta[-1].astype(np.float16), cat_now=cat_now.astype(np.int8), lats=lats, lons=lons,
                        land=land, leads=np.array(LEADS), issued=np.array(str(issue.date())))
    if make_plots:
        plot_outlook(out_dir, meta, lats, lons, land, ssta[-1], cat_now, p_mhw)
    from kadalcast.bulletin import all_bulletins

    meta["bulletins"] = all_bulletins(meta)
    meta["runtime_sec"] = round(time.time() - t0, 1)
    (out_dir / "latest.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    arch = out_dir / "archive"
    arch.mkdir(exist_ok=True)
    (arch / f"{issue.date()}.json").write_text(
        json.dumps({k: meta[k] for k in ("issued", "regions", "sites")}, ensure_ascii=False), encoding="utf-8")
    return meta


def plot_outlook(out_dir, meta, lats, lons, land, ssta_now, cat_now, p_mhw):
    from kadalcast.viz import CATEGORY_CMAP, DIVERGING, SEQ_RED, TEXT2, map_axes, plt, style

    style()
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.2))
    v = 3.0
    im = axes[0].pcolormesh(lons, lats, np.where(land, np.nan, ssta_now), cmap=DIVERGING, vmin=-v, vmax=v,
                            shading="auto")
    map_axes(axes[0], lons, lats, land)
    axes[0].set_title(f"Observed SST anomaly, {meta['issued']}")
    fig.colorbar(im, ax=axes[0], shrink=0.8, label="°C vs 1983–2012")
    im = axes[1].pcolormesh(lons, lats, np.where(land, np.nan, cat_now), cmap=CATEGORY_CMAP, vmin=-0.5, vmax=4.5,
                            shading="auto")
    map_axes(axes[1], lons, lats, land)
    axes[1].set_title("Marine-heatwave category today (Hobday)")
    cb = fig.colorbar(im, ax=axes[1], shrink=0.8, ticks=[0, 1, 2, 3, 4])
    cb.ax.set_yticklabels(["None", "Moderate", "Strong", "Severe", "Extreme"])
    fig.savefig(out_dir / "now.png")
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11, 10))
    for ax, L in zip(axes.ravel(), (7, 14, 21, 28)):
        k = meta["leads"].index(L)
        im = ax.pcolormesh(lons, lats, p_mhw[k], cmap=SEQ_RED, vmin=0, vmax=1, shading="auto")
        map_axes(ax, lons, lats, land)
        ax.set_title(f"Day {L} ({meta['target_dates'][k]}): P(MHW conditions)")
    fig.colorbar(im, ax=axes, shrink=0.6, label="Probability SST exceeds the 90th-percentile threshold")
    fig.text(0.02, 0.06, f"KadalCast forecast issued {meta['issued']} from NOAA OISST v2.1. "
             "Probabilities from a probabilistic U-Net, verified 2019–2026.", color=TEXT2, fontsize=8)
    fig.savefig(out_dir / "outlook.png")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--offline", action="store_true", help="no network: forecast from the local day cache only")
    a = ap.parse_args()
    meta = run(Path(a.out), offline=a.offline)
    print(json.dumps({"issued": meta["issued"], "status": meta["status"]["state"],
                      "data_age_days": meta["data_age_days"], "runtime_sec": meta.get("runtime_sec"),
                      "downloaded_mb": round((meta.get("connectivity") or {}).get("bytes_downloaded", 0) / 1e6, 2),
                      "karnataka_now": meta["regions"]["karnataka_coast"]["now_fraction_in_mhw"],
                      "karnataka_p_mhw_day14": meta["regions"]["karnataka_coast"]["mean_prob_mhw"][13]}, indent=1))


if __name__ == "__main__":
    main()
