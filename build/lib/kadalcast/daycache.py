"""Local rolling cache of daily OISST domain cut-outs, for weak or intermittent connectivity.

* A cold start downloads the 90-day input window once (~140 MB of global files; ~3 MB is kept on disk).
* After that, a daily run downloads **only the new day(s)** (~1.5 MB/day) and refreshes preliminary
  days once NOAA publishes their final versions.
* If the network is down or a download fails, the forecaster carries on from the cache. Short gaps
  (<= 3 days) are interpolated, and the forecast is flagged with its data age instead of failing.
"""
from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from kadalcast.config import DATA_DIR, INDEX_BOXES

WINDOW_DAYS = 90
KEEP_DAYS = 120
MAX_GAP_DAYS = 3


def cache_dir() -> Path:
    d = Path(os.environ.get("KADALCAST_CACHE", DATA_DIR / "daycache"))
    d.mkdir(parents=True, exist_ok=True)
    return d


class InsufficientData(RuntimeError):
    """Not enough recent days in the cache to build a model input window."""


@dataclass
class SyncReport:
    network_ok: bool = True
    listed_latest: str | None = None
    fetched: list[str] = field(default_factory=list)
    refreshed_final: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    bytes_downloaded: int = 0
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["n_fetched"] = len(self.fetched) + len(self.refreshed_final)
        return d


def _path(day: str) -> Path:
    return cache_dir() / f"oisst_{day}.npz"


def cached_days() -> list[str]:
    out = []
    for p in cache_dir().glob("oisst_*.npz"):
        m = re.match(r"oisst_(\d{8})\.npz$", p.name)
        if m:
            out.append(m.group(1))
    return sorted(out)


def write_day(day: str, sst: np.ndarray, idx: dict[str, float], key: str) -> None:
    tmp = _path(day).with_suffix(".tmp.npz")
    np.savez_compressed(tmp, sst=sst.astype(np.float32), key=np.array(key),
                        **{k: np.float64(v) for k, v in idx.items()})
    tmp.replace(_path(day))


def read_day(day: str) -> tuple[np.ndarray, dict[str, float], str]:
    with np.load(_path(day)) as z:
        return z["sst"], {k: float(z[k]) for k in INDEX_BOXES}, str(z["key"])


def sync(n_days: int = WINDOW_DAYS, workers: int = 8, retries: int = 4, list_fn=None, fetch_fn=None,
         today: date | None = None) -> SyncReport:
    """Bring the cache up to date with the newest ``n_days`` available days. Never raises on network errors."""
    from kadalcast.data import oisst

    list_fn = list_fn or oisst.list_keys
    fetch_fn = fetch_fn or (lambda key: oisst.fetch_day_sized(key, retries=retries, timeout=60, max_backoff=8))
    rep = SyncReport()
    today = today or date.today()
    keys: dict[str, str] = {}
    try:
        for y in (today.year - 1, today.year):
            keys.update(list_fn(y))
    except Exception as e:  # offline, DNS failure, proxy refusal ...
        rep.network_ok = False
        rep.errors.append(f"listing failed: {type(e).__name__}: {e}"[:300])
        return rep
    if not keys:
        rep.network_ok = False
        rep.errors.append("listing returned no files")
        return rep
    wanted = sorted(keys)[-n_days:]
    rep.listed_latest = wanted[-1]
    have = set(cached_days())
    todo = []
    for d in wanted:
        if d not in have:
            todo.append((d, "new"))
        else:
            _, _, old_key = read_day(d)
            if "_preliminary" in old_key and "_preliminary" not in keys[d]:
                todo.append((d, "final"))

    def work(item):
        d, kind = item
        try:
            sst, idx, nbytes = fetch_fn(keys[d])
            write_day(d, sst, idx, keys[d])
            return d, kind, nbytes, None
        except Exception as e:
            return d, kind, 0, f"{d}: {type(e).__name__}: {e}"[:200]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for d, kind, nbytes, err in ex.map(work, todo):
            rep.bytes_downloaded += nbytes
            if err:
                rep.failed.append(d)
                rep.errors.append(err)
            elif kind == "new":
                rep.fetched.append(d)
            else:
                rep.refreshed_final.append(d)
    prune()
    return rep


def prune(keep_days: int = KEEP_DAYS) -> None:
    days = cached_days()
    if not days:
        return
    cutoff = (pd.Timestamp(days[-1]) - pd.Timedelta(days=keep_days)).strftime("%Y%m%d")
    for d in days:
        if d < cutoff:
            _path(d).unlink(missing_ok=True)


def assemble_window(n_days: int = WINDOW_DAYS, max_gap: int = MAX_GAP_DAYS):
    """Return (dates, sst, raw_idx, info) for the newest ``n_days`` ending at the latest cached day.

    Gaps of up to ``max_gap`` consecutive days are linearly interpolated; longer gaps raise InsufficientData.
    """
    days = cached_days()
    if not days:
        raise InsufficientData("cache is empty")
    end = pd.Timestamp(days[-1])
    rng = pd.date_range(end - pd.Timedelta(days=n_days - 1), end, freq="D")
    have = set(days)
    present = np.array([d.strftime("%Y%m%d") in have for d in rng])
    if not present[0]:
        raise InsufficientData(f"window start {rng[0].date()} not cached ({present.sum()}/{n_days} days present)")
    run = longest = 0
    for ok in present:
        run = 0 if ok else run + 1
        longest = max(longest, run)
    if longest > max_gap:
        raise InsufficientData(f"gap of {longest} days in the last {n_days} days (max {max_gap})")
    first = read_day(days[-1])[0]
    sst = np.full((n_days,) + first.shape, np.nan, np.float32)
    raw = {k: np.full(n_days, np.nan) for k in INDEX_BOXES}
    prelim = 0
    for i, d in enumerate(rng):
        if present[i]:
            s, idx, key = read_day(d.strftime("%Y%m%d"))
            sst[i] = s
            for k in INDEX_BOXES:
                raw[k][i] = idx[k]
            prelim += "_preliminary" in key
    missing = int((~present).sum())
    if missing:  # linear interpolation in time, cell by cell
        t = np.arange(n_days)
        ok = present
        flat = sst.reshape(n_days, -1)
        for j in range(flat.shape[1]):
            col = flat[:, j]
            if np.isfinite(col[ok]).all():
                col[~ok] = np.interp(t[~ok], t[ok], col[ok])
        for k in INDEX_BOXES:
            raw[k][~ok] = np.interp(t[~ok], t[ok], raw[k][ok])
    info = {"interpolated_days": missing, "preliminary_days": int(prelim),
            "window": [str(rng[0].date()), str(rng[-1].date())]}
    return rng, sst, raw, info


def age_days(issued: str, today: date | None = None) -> int:
    today = today or date.today()
    return (today - datetime.strptime(issued, "%Y-%m-%d").date()).days
