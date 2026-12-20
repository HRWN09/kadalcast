"""Download NOAA OISST v2.1 daily files from AWS Open Data, subset the domain, derive climate indices.

Each daily global file (~1.5 MB netCDF) is streamed into memory, never written to disk:
  * the Arabian Sea domain (112 x 112 cells at 0.25 deg) is cut out and stored,
  * area-weighted box means for Nino-3.4 and the two IOD poles are computed from the global field.

Output: one compressed shard per year, ``data/raw/oisst_<year>.npz`` with keys
``dates`` (datetime64[D]), ``sst`` (n, 112, 112) float32 (NaN on land), ``nino34``, ``iod_west``, ``iod_east``.

Usage:
    python -m kadalcast.data.oisst --start 1982 --end 2026 --workers 16
"""
from __future__ import annotations

import argparse
import re
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import numpy as np
import requests

from kadalcast.config import DATA_DIR, DOMAIN, INDEX_BOXES, OISST_BUCKET_URL, OISST_PREFIX, lat_index, lon_index

RAW_DIR = DATA_DIR / "raw"
_S3_NS = {"s3": "http://s3.amazonaws.com/doc/2006-03-01/"}
_DATE_RE = re.compile(r"oisst-avhrr-v02r01\.(\d{8})(_preliminary)?\.nc$")

# HDF5 (behind netCDF4) is not thread-safe: downloads run in parallel, parsing is serialised.
_NC_LOCK = threading.Lock()
_LATS = np.arange(-89.875, 90.0, 0.25)
_COSLAT = np.cos(np.deg2rad(_LATS)).astype(np.float64)


def list_keys(year: int | None = None, session: requests.Session | None = None) -> dict[str, str]:
    """Return {YYYYMMDD: key} for all OISST daily files (optionally of one year).

    When both a final and a preliminary file exist for a day, the final one wins.
    """
    s = session or requests.Session()
    prefix = OISST_PREFIX + (f"{year}" if year else "")
    out: dict[str, tuple[str, bool]] = {}
    token = None
    while True:
        params = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
        if token:
            params["continuation-token"] = token
        r = s.get(OISST_BUCKET_URL + "/", params=params, timeout=60)
        r.raise_for_status()
        root = ET.fromstring(r.content)
        for c in root.findall("s3:Contents", _S3_NS):
            key = c.find("s3:Key", _S3_NS).text
            m = _DATE_RE.search(key)
            if not m:
                continue
            d, prelim = m.group(1), bool(m.group(2))
            if d not in out or (out[d][1] and not prelim):
                out[d] = (key, prelim)
        if root.find("s3:IsTruncated", _S3_NS).text == "true":
            token = root.find("s3:NextContinuationToken", _S3_NS).text
        else:
            break
    return {d: k for d, (k, _) in sorted(out.items())}


def _box_mean(sst: np.ndarray, box: tuple[float, float, float, float]) -> float:
    la0, la1, lo0, lo1 = box
    i0, i1 = lat_index(la0 + 0.125), lat_index(la1 - 0.125) + 1
    j0, j1 = lon_index(lo0 + 0.125), lon_index(lo1 - 0.125) + 1
    sub = sst[i0:i1, j0:j1]
    w = np.broadcast_to(_COSLAT[i0:i1, None], sub.shape)
    ok = np.isfinite(sub)
    return float((sub[ok] * w[ok]).sum() / w[ok].sum())


def fetch_day_sized(key: str, retries: int = 6, timeout: float = 120,
                    max_backoff: float = 30) -> tuple[np.ndarray, dict[str, float], int]:
    """Download one daily file; return (domain SST, index box means, bytes transferred).

    Retries with exponential backoff, so it survives flaky or slow links. Raises RuntimeError after ``retries``.
    """
    import netCDF4  # imported lazily so worker processes import it independently

    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            r = requests.get(f"{OISST_BUCKET_URL}/{key}", timeout=timeout)
            r.raise_for_status()
            with _NC_LOCK, netCDF4.Dataset("inmemory.nc", memory=r.content) as ds:
                v = ds.variables["sst"]
                v.set_auto_maskandscale(True)
                arr = v[0, 0, :, :]
                sst = np.ma.filled(arr.astype(np.float32), np.nan)
            region = sst[DOMAIN.lat_slice, DOMAIN.lon_slice].copy()
            idx = {name: _box_mean(sst, box) for name, box in INDEX_BOXES.items()}
            return region, idx, len(r.content)
        except Exception as e:  # network hiccups, truncated bodies, corrupt files
            last_err = e
            if attempt < retries - 1:
                time.sleep(min(2**attempt, max_backoff))
    raise RuntimeError(f"failed to fetch {key}: {last_err}")


def fetch_day(key: str, retries: int = 6) -> tuple[np.ndarray, dict[str, float]]:
    """Download one daily file and return (domain SST, index box means)."""
    region, idx, _ = fetch_day_sized(key, retries)
    return region, idx


def _fetch_task(args):
    d, key = args
    region, idx = fetch_day(key)
    return d, region, idx


def download_year(year: int, keys: dict[str, str], workers: int, out_dir: Path = RAW_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"oisst_{year}.npz"
    items = sorted((d, k) for d, k in keys.items() if d.startswith(str(year)))
    results: dict[str, tuple[np.ndarray, dict]] = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_fetch_task, it) for it in items]
        for f in as_completed(futs):
            d, region, idx = f.result()
            results[d] = (region, idx)
    days = sorted(results)
    dates = np.array([np.datetime64(f"{d[:4]}-{d[4:6]}-{d[6:]}") for d in days], dtype="datetime64[D]")
    sst = np.stack([results[d][0] for d in days]).astype(np.float32)
    payload = {"dates": dates, "sst": sst}
    for name in INDEX_BOXES:
        payload[name] = np.array([results[d][1][name] for d in days], dtype=np.float32)
    payload["keys"] = np.array([keys[d] for d in days])
    tmp = out.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **payload)
    tmp.replace(out)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=1982)
    ap.add_argument("--end", type=int, default=date.today().year)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--force", action="store_true", help="re-download complete years")
    args = ap.parse_args()

    session = requests.Session()
    this_year = date.today().year
    for year in range(args.start, args.end + 1):
        out = RAW_DIR / f"oisst_{year}.npz"
        keys = list_keys(year, session)
        if not keys:
            print(f"{year}: no files")
            continue
        if out.exists() and not args.force:
            with np.load(out) as z:
                have = len(z["dates"])
                prelim_left = any("_preliminary" in str(k) for k in z["keys"])
            final_now = not any("_preliminary" in k for k in keys.values())
            if have == len(keys) and (not prelim_left or not final_now) and year != this_year:
                print(f"{year}: up to date ({have} days)")
                continue
        t0 = time.time()
        download_year(year, keys, args.workers)
        print(f"{year}: {len(keys)} days in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
