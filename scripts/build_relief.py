"""Pack real terrain, coastline and seafloor for the 3D website into one small PNG.

Source: Terrain Tiles on AWS Open Data (Mapzen/Tilezen "terrarium" tiles), which blend SRTM, GMTED2010 and,
over the sea, NOAA ETOPO1 bathymetry. https://registry.opendata.aws/terrain-tiles/

Output `showcase/public/relief.png` (RGB, N x (N + 4)), covering exactly the 3D surface
(50.125-77.875 E, 0.125-27.875 N, row 0 = north):
  R  land height, 255 * sqrt(metres / 4000), 0 over the sea
  G  signed distance to the coast, 128 + 6 * pixels (sea positive), so the shoreline stays sharp at any zoom
  B  unused (0)
The last 4 rows hold the sea depth under the north, east, south and west edges, 255 * sqrt(metres / 5500):
they draw the seabed profile on the cut sides of the block.

    python scripts/build_relief.py            # needs numpy, scipy, pillow and network access
"""
from __future__ import annotations

import io
import math
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "showcase" / "public" / "relief.png"
URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
LON0, LON1, LAT0, LAT1 = 50.125, 77.875, 0.125, 27.875
Z, N = 6, 640


def tile_xy(lon: np.ndarray, lat: np.ndarray, z: int) -> tuple[np.ndarray, np.ndarray]:
    """Web-Mercator position in units of tiles."""
    n = 2**z
    r = np.radians(lat)
    return (lon + 180) / 360 * n, (1 - np.log(np.tan(r) + 1 / np.cos(r)) / math.pi) / 2 * n


def fetch(x: int, y: int) -> tuple[int, int, np.ndarray]:
    with urllib.request.urlopen(URL.format(z=Z, x=x, y=y), timeout=60) as r:
        a = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB")).astype(np.float64)
    return x, y, a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def main() -> None:
    lon = np.linspace(LON0, LON1, N)
    lat = np.linspace(LAT1, LAT0, N)
    fx, fy = tile_xy(lon, lat, Z)
    x0, x1, y0, y1 = int(fx.min()), int(fx.max()), int(fy.min()), int(fy.max())
    jobs = [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    mosaic = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256))
    with ThreadPoolExecutor(8) as ex:
        for x, y, a in ex.map(lambda j: fetch(*j), jobs):
            mosaic[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = a
    # area-average before sampling so ridges keep their mass at the coarser grid
    mosaic = ndimage.gaussian_filter(mosaic, 0.8)
    gy, gx = np.meshgrid((fy - y0) * 256 - 0.5, (fx - x0) * 256 - 0.5, indexing="ij")
    elev = ndimage.map_coordinates(mosaic, [gy, gx], order=1, mode="nearest")

    land = elev > 0
    lab, k = ndimage.label(land)  # drop specks (atolls sit below this grid) and fill inland pools
    sizes = ndimage.sum_labels(land, lab, np.arange(1, k + 1))
    land = np.isin(lab, 1 + np.flatnonzero(sizes >= 12))
    sea_lab, k = ndimage.label(~land)
    sizes = ndimage.sum_labels(~land, sea_lab, np.arange(1, k + 1))
    land = ~np.isin(sea_lab, 1 + np.flatnonzero(sizes >= 400))
    dist = ndimage.distance_transform_edt(~land) - ndimage.distance_transform_edt(land)
    dist = ndimage.gaussian_filter(dist, 0.9)

    hills = ndimage.gaussian_filter(np.where(land, np.clip(elev, 0, 4000), 0), 1.1)  # what the mesh can carry without spikes
    r = np.where(land, 255 * np.sqrt(hills / 4000), 0)
    g = np.clip(128 + 6 * dist, 0, 255)
    depth = np.where(land, 0, np.clip(-elev, 0, 5500))
    edges = np.stack([depth[0], depth[:, -1], depth[-1], depth[:, 0]])
    edges = 255 * np.sqrt(ndimage.gaussian_filter1d(edges, 1.2, axis=1) / 5500)

    img = np.zeros((N + 4, N, 3), np.uint8)
    img[:N, :, 0], img[:N, :, 1] = np.round(r), np.round(g)
    img[N:, :, 0] = np.round(edges)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(OUT, optimize=True)
    print(f"{OUT.relative_to(ROOT)}: {OUT.stat().st_size / 1024:.0f} KB, land {land.mean():.1%}, "
          f"highest {elev[land].max():.0f} m, deepest edge {depth.max():.0f} m")


if __name__ == "__main__":
    main()
