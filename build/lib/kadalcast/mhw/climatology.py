"""Hobday et al. (2016) day-of-year climatology and 90th-percentile MHW threshold.

* Day-of-year on a 366-day calendar (non-leap years skip Feb-29, i.e. 1 Mar is always doy 61).
* For each doy, pool all baseline-period values within an 11-day window (+-5 days).
* Mean and 90th percentile are then smoothed with a 31-day circular moving average.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WINDOW_HALF_WIDTH = 5
SMOOTH_WIDTH = 31
PCTILE = 90.0


def doy366(dates) -> np.ndarray:
    """1..366 day-of-year where 1 March is always day 61 (Hobday convention)."""
    idx = pd.DatetimeIndex(dates)
    doy = idx.day_of_year.to_numpy().copy()
    shift = (~idx.is_leap_year) & (idx.month > 2)
    doy[shift] += 1
    return doy


def _circular_smooth(x: np.ndarray, width: int) -> np.ndarray:
    """Moving average along axis 0 with wrap-around; NaN-aware."""
    half = width // 2
    padded = np.concatenate([x[-half:], x, x[:half]], axis=0)
    valid = np.isfinite(padded)
    filled = np.where(valid, padded, 0.0)
    cs = np.cumsum(np.concatenate([np.zeros_like(filled[:1]), filled], axis=0), axis=0)
    cn = np.cumsum(np.concatenate([np.zeros_like(valid[:1], dtype=np.int32), valid.astype(np.int32)], axis=0), axis=0)
    s = cs[width:] - cs[:-width]
    n = cn[width:] - cn[:-width]
    with np.errstate(invalid="ignore", divide="ignore"):
        out = s / n
    return out[: x.shape[0]].astype(np.float32)


def compute_climatology(
    sst: np.ndarray,
    dates,
    clim_start: str,
    clim_end: str,
    pctile: float = PCTILE,
    window_half_width: int = WINDOW_HALF_WIDTH,
    smooth_width: int = SMOOTH_WIDTH,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (clim, thresh), each of shape (366, *sst.shape[1:]).

    sst: (time, ...) array; dates: matching sequence of dates.
    """
    dates = pd.DatetimeIndex(dates)
    sel = (dates >= pd.Timestamp(clim_start)) & (dates <= pd.Timestamp(clim_end))
    base = sst[sel]
    d = doy366(dates[sel])
    clim = np.full((366,) + sst.shape[1:], np.nan, dtype=np.float32)
    thresh = np.full_like(clim, np.nan)
    for k in range(1, 367):
        dist = np.abs(d - k)
        dist = np.minimum(dist, 366 - dist)
        pool = base[dist <= window_half_width]
        with np.errstate(all="ignore"):
            import warnings

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                clim[k - 1] = np.nanmean(pool, axis=0)
                thresh[k - 1] = np.nanpercentile(pool, pctile, axis=0)
    return _circular_smooth(clim, smooth_width), _circular_smooth(thresh, smooth_width)


def anomalies(sst: np.ndarray, dates, clim: np.ndarray) -> np.ndarray:
    """SST anomaly relative to the day-of-year climatology."""
    return (sst - clim[doy366(dates) - 1]).astype(np.float32)
