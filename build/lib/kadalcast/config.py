"""Central configuration: spatial domain, data paths, temporal splits."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(os.environ.get("KADALCAST_ROOT", Path(__file__).resolve().parents[2]))
DATA_DIR = Path(os.environ.get("KADALCAST_DATA", ROOT / "data"))
ARTIFACTS_DIR = ROOT / "artifacts"
FIGURES_DIR = ROOT / "docs" / "figures"

# NOAA OISST v2.1 on the AWS Open Data registry (public, no credentials).
OISST_BUCKET_URL = "https://noaa-cdr-sea-surface-temp-optimum-interpolation-pds.s3.amazonaws.com"
OISST_PREFIX = "data/v2.1/avhrr/"

# OISST native grid: 0.25 deg, lat -89.875..89.875 (720), lon 0.125..359.875 (1440)
GRID_RES = 0.25


def lat_index(lat: float) -> int:
    return int(round((lat - (-89.875)) / GRID_RES))


def lon_index(lon: float) -> int:
    return int(round((lon % 360 - 0.125) / GRID_RES))


@dataclass(frozen=True)
class Domain:
    """Arabian Sea + south-eastern Arabian Sea / Laccadive Sea, 0-28N, 50-78E (112 x 112 cells)."""

    name: str = "arabian_sea"
    lat_min: float = 0.125
    lat_max: float = 27.875
    lon_min: float = 50.125
    lon_max: float = 77.875

    @property
    def lat_slice(self) -> slice:
        return slice(lat_index(self.lat_min), lat_index(self.lat_max) + 1)

    @property
    def lon_slice(self) -> slice:
        return slice(lon_index(self.lon_min), lon_index(self.lon_max) + 1)

    @property
    def shape(self) -> tuple[int, int]:
        return (self.lat_slice.stop - self.lat_slice.start, self.lon_slice.stop - self.lon_slice.start)

    def lats(self):
        import numpy as np

        return np.round(np.arange(self.lat_min, self.lat_max + 1e-6, GRID_RES), 3)

    def lons(self):
        import numpy as np

        return np.round(np.arange(self.lon_min, self.lon_max + 1e-6, GRID_RES), 3)


DOMAIN = Domain()

# Named sub-regions used for evaluation and reporting (lat_min, lat_max, lon_min, lon_max).
REGIONS: dict[str, tuple[float, float, float, float]] = {
    "arabian_sea": (0.0, 28.0, 50.0, 78.0),
    # Coastal shelf off Karnataka (Karwar - Mangaluru), where Malpe/Mangaluru fleets operate.
    "karnataka_coast": (12.5, 15.5, 72.5, 75.0),
    # South-eastern Arabian Sea upwelling zone, Kerala / oil-sardine grounds.
    "kerala_coast": (8.0, 12.5, 74.0, 77.0),
    # Northern Arabian Sea (Gujarat - Oman), cyclone-prone basin interior.
    "north_arabian_sea": (18.0, 25.0, 58.0, 70.0),
    # Lakshadweep island group (coral atolls).
    "lakshadweep": (8.0, 12.5, 71.5, 74.0),
}

# Fishing harbours and reefs along India's west coast (+ Lakshadweep), north to south.
# id -> (English name, Kannada name, state, lat, lon). Forecasts use the nearest *ocean* grid cell.
SITE_INFO: dict[str, tuple[str, str, str, float, float]] = {
    "porbandar": ("Porbandar", "ಪೋರಬಂದರ್", "Gujarat", 21.63, 69.60),
    "veraval": ("Veraval", "ವೆರಾವಲ್", "Gujarat", 20.90, 70.37),
    "mumbai": ("Mumbai (Sassoon Dock)", "ಮುಂಬೈ", "Maharashtra", 18.91, 72.83),
    "ratnagiri": ("Ratnagiri", "ರತ್ನಾಗಿರಿ", "Maharashtra", 16.99, 73.28),
    "malvan": ("Malvan", "ಮಾಲ್ವಣ್", "Maharashtra", 16.06, 73.46),
    "vasco": ("Vasco da Gama", "ವಾಸ್ಕೋ (ಗೋವಾ)", "Goa", 15.40, 73.80),
    "karwar": ("Karwar", "ಕಾರವಾರ", "Karnataka", 14.80, 74.12),
    "honnavar": ("Honnavar", "ಹೊನ್ನಾವರ", "Karnataka", 14.28, 74.44),
    "netrani": ("Netrani Island reef", "ನೇತ್ರಾಣಿ ದ್ವೀಪ", "Karnataka", 14.02, 74.32),
    "bhatkal": ("Bhatkal", "ಭಟ್ಕಳ", "Karnataka", 13.98, 74.55),
    "gangolli": ("Gangolli", "ಗಂಗೊಳ್ಳಿ", "Karnataka", 13.65, 74.67),
    "malpe": ("Malpe (Udupi)", "ಮಲ್ಪೆ (ಉಡುಪಿ)", "Karnataka", 13.35, 74.70),
    "mangaluru": ("Mangaluru", "ಮಂಗಳೂರು", "Karnataka", 12.85, 74.83),
    "kasaragod": ("Kasaragod", "ಕಾಸರಗೋಡು", "Kerala", 12.50, 74.98),
    "beypore": ("Beypore (Kozhikode)", "ಬೇಪೂರ್ (ಕೋಳಿಕ್ಕೋಡ್)", "Kerala", 11.17, 75.80),
    "kochi": ("Kochi", "ಕೊಚ್ಚಿ", "Kerala", 9.95, 76.25),
    "neendakara": ("Neendakara (Kollam)", "ನೀಂಡಕರ (ಕೊಲ್ಲಂ)", "Kerala", 8.94, 76.54),
    "vizhinjam": ("Vizhinjam", "ವಿಳಿಂಜಂ", "Kerala", 8.38, 76.99),
    "kavaratti": ("Kavaratti", "ಕವರಟ್ಟಿ", "Lakshadweep", 10.56, 72.62),
    "agatti": ("Agatti", "ಅಗತ್ತಿ", "Lakshadweep", 10.86, 72.19),
}
DEFAULT_SITE = "malpe"
# Backwards-compatible view: English name -> (lat, lon)
SITES: dict[str, tuple[float, float]] = {v[0]: (v[3], v[4]) for v in SITE_INFO.values()}

# INCOIS-style marine-heatwave levels: degC above the 90th-percentile threshold.
LEVELS: dict[str, float] = {"watch": 0.0, "alert": 0.5, "warning": 1.0}

# Climate-index boxes, computed from the *global* OISST field before subsetting.
INDEX_BOXES: dict[str, tuple[float, float, float, float]] = {
    "nino34": (-5.0, 5.0, 190.0, 240.0),
    "iod_west": (-10.0, 10.0, 50.0, 70.0),
    "iod_east": (-10.0, 0.0, 90.0, 110.0),
}


@dataclass(frozen=True)
class Splits:
    """Strict chronological splits. The test period includes the record-warm 2023-2026 years."""

    clim_start: str = "1983-01-01"  # 30-year fixed baseline, Hobday et al. (2016) convention
    clim_end: str = "2012-12-31"
    train_start: str = "1982-03-01"
    train_end: str = "2014-12-31"
    val_start: str = "2015-03-01"
    val_end: str = "2018-12-31"
    test_start: str = "2019-03-01"
    test_end: str = "2026-12-31"


SPLITS = Splits()


@dataclass(frozen=True)
class ModelConfig:
    # Input history: offsets (days before issue date) of SST-anomaly frames fed to the network.
    history_offsets: tuple[int, ...] = (0, 1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60)
    # Forecast leads in days.
    leads: tuple[int, ...] = tuple(range(1, 29))
    base_channels: int = 32
    dropout: float = 0.1
    batch_size: int = 16
    lr: float = 1.5e-3
    weight_decay: float = 1e-4
    epochs: int = 30
    seed: int = 42
    extra: dict = field(default_factory=dict)


MODEL = ModelConfig()
