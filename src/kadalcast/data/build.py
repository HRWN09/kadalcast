"""Assemble yearly OISST shards into an analysis-ready cube and derive MHW products.

Outputs
-------
data/processed/cube.nc        sst, ssta, mhw category per day/cell; nino34/dmi anomaly indices
artifacts/climatology.npz     366-day clim + 90th-pct threshold (int16, 0.01 degC), land mask, grid
artifacts/index_climatology.json   daily climatology of the index boxes (for operational anomalies)

Usage:
    python -m kadalcast.data.build
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import xarray as xr

from kadalcast.config import ARTIFACTS_DIR, DATA_DIR, DOMAIN, INDEX_BOXES, SPLITS
from kadalcast.data.oisst import RAW_DIR
from kadalcast.mhw.climatology import anomalies, compute_climatology, doy366
from kadalcast.mhw.detect import category, mhw_mask

PROCESSED_DIR = DATA_DIR / "processed"
CUBE_PATH = PROCESSED_DIR / "cube.nc"
CLIM_PATH = ARTIFACTS_DIR / "climatology.npz"
INDEX_CLIM_PATH = ARTIFACTS_DIR / "index_climatology.json"
NAN_I16 = -32768


def load_shards() -> tuple[pd.DatetimeIndex, np.ndarray, dict[str, np.ndarray]]:
    files = sorted(RAW_DIR.glob("oisst_*.npz"))
    if not files:
        raise FileNotFoundError(f"no shards in {RAW_DIR}; run `python -m kadalcast.data.oisst` first")
    dates, sst, idx = [], [], {k: [] for k in INDEX_BOXES}
    for f in files:
        with np.load(f) as z:
            dates.append(z["dates"])
            sst.append(z["sst"])
            for k in INDEX_BOXES:
                idx[k].append(z[k])
    d = pd.DatetimeIndex(np.concatenate(dates))
    s = np.concatenate(sst)
    ix = {k: np.concatenate(v).astype(np.float64) for k, v in idx.items()}
    order = np.argsort(d.values)
    d, s = d[order], s[order]
    ix = {k: v[order] for k, v in ix.items()}
    # Guarantee a gap-free daily axis (linear interpolation over any missing day).
    full = pd.date_range(d[0], d[-1], freq="D")
    if len(full) != len(d):
        print(f"filling {len(full) - len(d)} missing days by interpolation")
        pos = np.searchsorted(full.values, d.values)
        s_full = np.full((len(full),) + s.shape[1:], np.nan, np.float32)
        s_full[pos] = s
        da = xr.DataArray(s_full, dims=("time", "y", "x"), coords={"time": full}).interpolate_na("time")
        s = da.values.astype(np.float32)
        ix = {k: pd.Series(v, index=d).reindex(full).interpolate().to_numpy() for k, v in ix.items()}
        d = full
    return d, s, ix


def encode_i16(x: np.ndarray) -> np.ndarray:
    out = np.round(x * 100).astype(np.float64)
    out[~np.isfinite(out)] = NAN_I16
    return out.astype(np.int16)


def decode_i16(x: np.ndarray) -> np.ndarray:
    out = x.astype(np.float32) / 100.0
    out[x == NAN_I16] = np.nan
    return out


def save_climatology(clim: np.ndarray, thresh: np.ndarray, land: np.ndarray) -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        CLIM_PATH,
        clim=encode_i16(clim),
        thresh=encode_i16(thresh),
        land=land,
        lats=DOMAIN.lats(),
        lons=DOMAIN.lons(),
        baseline=np.array([SPLITS.clim_start, SPLITS.clim_end]),
    )


def load_climatology(path=CLIM_PATH) -> dict[str, np.ndarray]:
    with np.load(path) as z:
        return {
            "clim": decode_i16(z["clim"]),
            "thresh": decode_i16(z["thresh"]),
            "land": z["land"].astype(bool),
            "lats": z["lats"],
            "lons": z["lons"],
        }


def index_anomalies(dates: pd.DatetimeIndex, raw: dict[str, np.ndarray]) -> tuple[dict[str, np.ndarray], dict]:
    """Daily anomalies of index boxes vs. the same fixed baseline; returns nino34 and DMI."""
    doy = doy366(dates)
    base = (dates >= pd.Timestamp(SPLITS.clim_start)) & (dates <= pd.Timestamp(SPLITS.clim_end))
    clim_tables, anoms = {}, {}
    for k, v in raw.items():
        s = pd.Series(v[base]).groupby(doy[base]).mean().reindex(range(1, 367)).interpolate()
        # Smooth with the same 31-day circular window used for the gridded climatology.
        arr = s.to_numpy()
        arr = np.convolve(np.concatenate([arr[-15:], arr, arr[:15]]), np.ones(31) / 31, mode="valid")
        clim_tables[k] = [round(float(a), 4) for a in arr]
        anoms[k] = v - arr[doy - 1]
    out = {"nino34": anoms["nino34"], "dmi": anoms["iod_west"] - anoms["iod_east"]}
    return out, clim_tables


def main() -> None:
    t0 = time.time()
    dates, sst, raw_idx = load_shards()
    print(f"loaded {len(dates)} days {dates[0].date()}..{dates[-1].date()} grid {sst.shape[1:]} ({time.time()-t0:.0f}s)")

    land = np.isnan(sst).mean(axis=0) > 0.5  # land / permanently missing
    clim, thresh = compute_climatology(sst, dates, SPLITS.clim_start, SPLITS.clim_end)
    clim[:, land] = np.nan
    thresh[:, land] = np.nan
    save_climatology(clim, thresh, land)
    print(f"climatology done ({time.time()-t0:.0f}s)")

    ssta = anomalies(sst, dates, clim)
    d = doy366(dates) - 1
    exceed = sst > thresh[d]
    in_event = mhw_mask(exceed)
    cat = category(sst, clim[d], thresh[d])
    mhw_cat = np.where(in_event, np.maximum(cat, 1), 0).astype(np.int8)
    print(f"MHW detection done ({time.time()-t0:.0f}s); ocean MHW-day fraction = {in_event[:, ~land].mean():.3f}")

    idx, idx_clim = index_anomalies(dates, raw_idx)
    INDEX_CLIM_PATH.write_text(json.dumps({"baseline": [SPLITS.clim_start, SPLITS.clim_end], "boxes": INDEX_BOXES,
                                           "daily_climatology": idx_clim}, indent=1), encoding="utf-8")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ds = xr.Dataset(
        {
            "sst": (("time", "lat", "lon"), sst),
            "ssta": (("time", "lat", "lon"), ssta),
            "mhw": (("time", "lat", "lon"), mhw_cat),
            "nino34": (("time",), idx["nino34"].astype(np.float32)),
            "dmi": (("time",), idx["dmi"].astype(np.float32)),
        },
        coords={"time": dates, "lat": DOMAIN.lats(), "lon": DOMAIN.lons()},
        attrs={
            "title": "KadalCast analysis cube: NOAA OISST v2.1, Arabian Sea domain",
            "source": "NOAA OISST v2.1 (AWS Open Data: noaa-cdr-sea-surface-temp-optimum-interpolation-pds)",
            "mhw_definition": "Hobday et al. 2016; fixed 1983-2012 baseline; 90th pct; categories Hobday et al. 2018",
        },
    )
    enc = {v: {"zlib": True, "complevel": 4} for v in ("sst", "ssta", "mhw")}
    tmp = CUBE_PATH.with_suffix(".tmp.nc")
    ds.to_netcdf(tmp, encoding=enc)
    tmp.replace(CUBE_PATH)
    print(f"wrote {CUBE_PATH} ({CUBE_PATH.stat().st_size/1e6:.0f} MB) in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
