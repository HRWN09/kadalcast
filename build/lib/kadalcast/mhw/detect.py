"""Marine-heatwave event detection (Hobday et al., 2016) and categories (Hobday et al., 2018).

An MHW is a period of >= 5 consecutive days with SST above the seasonally varying 90th-percentile
threshold; two events separated by a gap of <= 2 days are merged into one.

Categories use the intensity ratio r = (SST - clim) / (thresh - clim):
  1 Moderate (1 <= r < 2), 2 Strong (2 <= r < 3), 3 Severe (3 <= r < 4), 4 Extreme (r >= 4).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from kadalcast.mhw.climatology import doy366

MIN_DURATION = 5
MAX_GAP = 2
CATEGORY_NAMES = {0: "None", 1: "Moderate", 2: "Strong", 3: "Severe", 4: "Extreme"}


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[start, end) index pairs of True runs in a 1-D boolean array."""
    if mask.size == 0:
        return []
    m = np.concatenate([[False], mask.astype(bool), [False]])
    edges = np.flatnonzero(m[1:] != m[:-1])
    return list(zip(edges[0::2], edges[1::2]))


def event_runs(exceed: np.ndarray, min_duration: int = MIN_DURATION, max_gap: int = MAX_GAP) -> list[tuple[int, int]]:
    """Hobday event runs from a 1-D exceedance series: drop short runs, then merge small gaps."""
    runs = [(s, e) for s, e in _runs(exceed) if e - s >= min_duration]
    if not runs:
        return []
    merged = [list(runs[0])]
    for s, e in runs[1:]:
        if s - merged[-1][1] <= max_gap:
            merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(s, e) for s, e in merged]


def mhw_mask_1d(exceed: np.ndarray, min_duration: int = MIN_DURATION, max_gap: int = MAX_GAP) -> np.ndarray:
    out = np.zeros(exceed.shape, dtype=bool)
    for s, e in event_runs(exceed, min_duration, max_gap):
        out[s:e] = True
    return out


def mhw_mask(exceed: np.ndarray) -> np.ndarray:
    """Apply Hobday event logic independently to every grid cell. exceed: (time, ny, nx) bool."""
    t, ny, nx = exceed.shape
    flat = exceed.reshape(t, -1)
    out = np.zeros_like(flat, dtype=bool)
    active = np.flatnonzero(flat.any(axis=0))
    for j in active:
        out[:, j] = mhw_mask_1d(flat[:, j])
    return out.reshape(t, ny, nx)


def category(sst: np.ndarray, clim_t: np.ndarray, thresh_t: np.ndarray) -> np.ndarray:
    """Hobday-2018 category (0-4) of each value; 0 where SST is below threshold."""
    with np.errstate(invalid="ignore", divide="ignore"):
        r = (sst - clim_t) / np.maximum(thresh_t - clim_t, 1e-3)
    r = np.where(np.isfinite(r), r, 0.0)
    return np.clip(np.floor(r), 0, 4).astype(np.int8)


@dataclass
class Event:
    start: str
    end: str
    peak: str
    duration_days: int
    max_intensity_c: float  # peak SST - clim
    mean_intensity_c: float
    cumulative_intensity_cdays: float
    category: str


def detect_events(sst: np.ndarray, dates, clim: np.ndarray, thresh: np.ndarray) -> pd.DataFrame:
    """Detect events in a 1-D SST series (e.g. a regional mean) given 366-day clim/thresh curves."""
    dates = pd.DatetimeIndex(dates)
    d = doy366(dates) - 1
    c, th = clim[d], thresh[d]
    exceed = sst > th
    rows = []
    for s, e in event_runs(exceed):
        anom = sst[s:e] - c[s:e]
        k = int(np.nanargmax(anom))
        cat = category(sst[s:e], c[s:e], th[s:e]).max()
        rows.append(
            Event(
                start=str(dates[s].date()),
                end=str(dates[e - 1].date()),
                peak=str(dates[s + k].date()),
                duration_days=int(e - s),
                max_intensity_c=round(float(anom[k]), 3),
                mean_intensity_c=round(float(np.nanmean(anom)), 3),
                cumulative_intensity_cdays=round(float(np.nansum(anom)), 2),
                category=CATEGORY_NAMES[int(max(cat, 1))],
            )
        )
    return pd.DataFrame([asdict(r) for r in rows])
