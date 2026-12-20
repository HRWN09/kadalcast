"""Reference forecasts every learned model must beat.

* Climatology       : anomaly 0, spread = training-period std (per cell, calendar month, lead-independent);
                      exceedance probability = training-period exceedance frequency (per cell, month).
* Persistence       : today's anomaly persists unchanged (deterministic).
* Damped persistence: per cell / lead / calendar month regression y_{t+L} = a * x_t (an AR(1)-style red-noise
                      model) with Gaussian residual spread -> fully probabilistic statistical benchmark.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from kadalcast.features import LEADS, Cube


@dataclass
class BaselineParams:
    clim_std: np.ndarray  # (12, H, W)
    clim_freq: np.ndarray  # (12, H, W)  exceedance frequency in training period
    damp_a: np.ndarray  # (12, L, H, W)
    damp_sigma: np.ndarray  # (12, L, H, W)

    def save(self, path):
        np.savez_compressed(path, **{k: v.astype(np.float32) for k, v in self.__dict__.items()})

    @classmethod
    def load(cls, path):
        with np.load(path) as z:
            return cls(**{k: z[k] for k in z.files})


def fit_baselines(cube: Cube, issue_idx: np.ndarray) -> BaselineParams:
    months = cube.dates.month.to_numpy() - 1
    H, W = cube.land.shape
    L = len(LEADS)
    clim_std = np.zeros((12, H, W), np.float32)
    clim_freq = np.zeros((12, H, W), np.float32)
    damp_a = np.zeros((12, L, H, W), np.float32)
    damp_sigma = np.zeros((12, L, H, W), np.float32)
    for m in range(12):
        idx = issue_idx[months[issue_idx] == m]
        x = cube.ssta0[idx]
        clim_std[m] = x.std(0)
        thr_now = cube.thr_anom[cube.doy[idx]]
        clim_freq[m] = (x > thr_now).mean(0)
        sxx = (x * x).sum(0) + 1e-6
        for li, lead in enumerate(LEADS):
            y = cube.ssta0[idx + lead]
            a = (x * y).sum(0) / sxx
            r = y - a * x
            damp_a[m, li] = a
            damp_sigma[m, li] = np.sqrt((r * r).mean(0))
    floor = 0.02
    return BaselineParams(np.maximum(clim_std, floor), clim_freq, damp_a, np.maximum(damp_sigma, floor))


def predict(name: str, cube: Cube, i: int, params: BaselineParams):
    """Return (mu, sigma, prob) for issue index i; sigma/prob may be None."""
    x = cube.ssta0[i]
    m = cube.dates[i].month - 1
    L = len(LEADS)
    if name == "climatology":
        mu = np.zeros((L,) + x.shape, np.float32)
        sigma = np.broadcast_to(params.clim_std[m], mu.shape)
        target_months = (cube.dates[i] + pd.to_timedelta(list(LEADS), unit="D")).month - 1
        prob = params.clim_freq[np.asarray(target_months)]
        return mu, sigma, prob
    if name == "persistence":
        mu = np.broadcast_to(x, (L,) + x.shape).astype(np.float32)
        thr = cube.thr_anom[cube.doy[[i + lead for lead in LEADS]]] if i + max(LEADS) < len(cube.dates) else None
        prob = (mu > thr).astype(np.float32) if thr is not None else None
        return mu, None, prob
    if name == "damped_persistence":
        mu = params.damp_a[m] * x[None]
        return mu.astype(np.float32), params.damp_sigma[m], None
    raise ValueError(name)
