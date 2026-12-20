"""Turn the analysis cube into model-ready input tensors (shared by training, evaluation and live inference)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from kadalcast.config import DOMAIN, MODEL
from kadalcast.mhw.climatology import doy366

# Normalisation constants (degC); fixed so that live inference needs no fitted scaler.
SSTA_SCALE = 1.0
CLIM_MEAN, CLIM_SCALE = 27.5, 2.0
INDEX_SCALE = 1.0

HISTORY = MODEL.history_offsets
LEADS = MODEL.leads
MAX_HISTORY = max(HISTORY)
MAX_LEAD = max(LEADS)

BACKGROUND_DAYS = 90  # running-mean window for the slow "background warming" channel
_H = len(HISTORY) + 1
CHANNEL_GROUPS = {
    "ssta_history": list(range(len(HISTORY))),
    "ssta_90d_mean": [len(HISTORY)],
    "threshold_clim": [_H, _H + 1],
    "seasonality": [_H + 2, _H + 3],
    "climate_indices": [_H + 4 + k for k in range(4)],
    "coords_mask": [_H + 8, _H + 9, _H + 10],
}
N_CHANNELS = _H + 11
MIN_HISTORY = max(MAX_HISTORY, BACKGROUND_DAYS - 1)


@dataclass
class Cube:
    """In-memory arrays needed to build samples."""

    dates: pd.DatetimeIndex
    ssta: np.ndarray  # (T, H, W) float32, NaN on land
    clim: np.ndarray  # (366, H, W)
    thresh: np.ndarray  # (366, H, W)
    land: np.ndarray  # (H, W) bool
    nino34: np.ndarray  # (T,)
    dmi: np.ndarray  # (T,)

    def __post_init__(self):
        self.doy = doy366(self.dates) - 1
        self.thr_anom = np.nan_to_num(self.thresh - self.clim, nan=0.0).astype(np.float32)  # (366,H,W)
        self.ssta0 = np.nan_to_num(self.ssta, nan=0.0).astype(np.float32)
        self.ocean = ~self.land
        h, w = self.land.shape
        lat = np.linspace(-1, 1, h, dtype=np.float32)[:, None].repeat(w, 1)
        lon = np.linspace(-1, 1, w, dtype=np.float32)[None, :].repeat(h, 0)
        self.static = np.stack([lat, lon, self.ocean.astype(np.float32)])
        clim0 = np.nan_to_num(self.clim, nan=CLIM_MEAN)
        self.clim_norm = ((clim0 - CLIM_MEAN) / CLIM_SCALE).astype(np.float32)
        s = pd.Series(self.nino34)
        self.nino30 = s.rolling(30, min_periods=1).mean().to_numpy(np.float32)
        self.dmi30 = pd.Series(self.dmi).rolling(30, min_periods=1).mean().to_numpy(np.float32)
        cs = np.cumsum(self.ssta0, axis=0, dtype=np.float64)
        bg = cs.copy()
        bg[BACKGROUND_DAYS:] = cs[BACKGROUND_DAYS:] - cs[:-BACKGROUND_DAYS]
        n = np.minimum(np.arange(1, len(cs) + 1), BACKGROUND_DAYS)[:, None, None]
        self.ssta_bg = (bg / n).astype(np.float32)
        del cs, bg

    @classmethod
    def from_files(cls) -> Cube:
        import xarray as xr

        from kadalcast.data.build import CUBE_PATH, load_climatology

        clim = load_climatology()
        with xr.open_dataset(CUBE_PATH) as ds:
            return cls(
                dates=pd.DatetimeIndex(ds.time.values),
                ssta=ds.ssta.values.astype(np.float32),
                clim=clim["clim"],
                thresh=clim["thresh"],
                land=clim["land"],
                nino34=ds.nino34.values.astype(np.float32),
                dmi=ds.dmi.values.astype(np.float32),
            )

    # ------------------------------------------------------------------
    def valid_issue_indices(self, start: str, end: str, need_target: bool = True) -> np.ndarray:
        t = np.arange(len(self.dates))
        ok = (self.dates >= pd.Timestamp(start)) & (self.dates <= pd.Timestamp(end))
        ok &= t >= MIN_HISTORY
        if need_target:
            ok &= t + MAX_LEAD < len(self.dates)
        return t[ok]

    def inputs(self, i: int) -> np.ndarray:
        """(C, H, W) input tensor for issue index i."""
        h, w = self.land.shape
        hist = self.ssta0[[i - o for o in HISTORY]] / SSTA_SCALE
        d = self.doy[i]
        ang = 2 * np.pi * d / 366.0
        scal = np.array([np.sin(ang), np.cos(ang), self.nino34[i], self.nino30[i], self.dmi[i], self.dmi30[i]],
                        dtype=np.float32)
        scal[2:] /= INDEX_SCALE
        broadcast = np.broadcast_to(scal[:, None, None], (6, h, w))
        x = np.concatenate([hist, self.ssta_bg[i][None] / SSTA_SCALE, self.thr_anom[d][None] / SSTA_SCALE, self.clim_norm[d][None], broadcast, self.static])
        return x.astype(np.float32)

    def targets(self, i: int) -> tuple[np.ndarray, np.ndarray]:
        """(L, H, W) future anomalies and (L, H, W) threshold anomalies at each lead."""
        idx = [i + L for L in LEADS]
        y = self.ssta0[idx]
        thr = self.thr_anom[self.doy[idx]]
        return y.astype(np.float32), thr.astype(np.float32)


def assert_domain(cube: Cube) -> None:
    assert cube.land.shape == DOMAIN.shape, (cube.land.shape, DOMAIN.shape)
