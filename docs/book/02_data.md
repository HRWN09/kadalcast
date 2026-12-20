# Chapter 2: The data

## 2.1 NOAA OISST v2.1
**OISST** (Optimum Interpolation Sea Surface Temperature) is NOAA's daily global SST map. Each day NOAA combines
infrared satellite readings (AVHRR) with ships, buoys and Argo floats, fills gaps by **optimal interpolation** (a
statistical way of blending observations by their error and distance), and publishes one global grid:

* resolution **0.25°** (about 25–28 km near India), 720 latitudes × 1440 longitudes;
* daily since **1 September 1981**;
* the newest ~2 weeks are **preliminary** (`…_preliminary.nc`) and are later replaced by **final** files.

It is the same product NOAA's own heatwave tracker uses, and it is in the public domain.

## 2.2 Where it lives: AWS Open Data
Amazon hosts OISST for free in an S3 bucket (`noaa-cdr-sea-surface-temp-optimum-interpolation-pds`). An S3 bucket is a
web-accessible file store. Two kinds of request are used:

* **Listing**: `GET https://<bucket>.s3.amazonaws.com/?list-type=2&prefix=data/v2.1/avhrr/2026` returns XML with up
  to 1,000 file names per page (`list_keys()` in `src/kadalcast/data/oisst.py` follows the continuation tokens and
  prefers final files over preliminary ones).
* **Download**: a plain HTTPS GET of one file, about 1.5 MB.

## 2.3 netCDF in one minute
Each file is **netCDF4**, the standard self-describing format in climate science (internally it uses HDF5). It holds
named variables with dimensions (`sst[time, zlev, lat, lon]`), coordinates and attributes such as `scale_factor`.
SST is stored as compressed 16-bit integers and scaled back to °C on read. Land and sea ice are *masked*.

## 2.4 The ingestion trick: stream, cut, discard
The full archive is 16,423 files × 1.5 MB ≈ **25 GB**. A laptop-sized design never stores it:

```
for each day (in parallel processes):
    bytes = GET file                    # ~1.5 MB in memory
    ds = netCDF4.Dataset(memory=bytes)  # open without touching disk
    sst = ds["sst"][0, 0]               # global 720×1440 field, NaN on land
    region = sst[360:472, 200:312]      # Arabian Sea, 112×112
    indices = box means of the GLOBAL field (Niño-3.4, IOD west, IOD east)
```

Each year is saved as one compressed shard (`data/raw/oisst_YYYY.npz`). The whole download takes ~7 minutes with 24
processes and keeps **~220 MB**. See `fetch_day_sized()` and `download_year()`.

**A real bug and its fix.** HDF5 (under netCDF4) is *not thread-safe*. The bulk downloader used *processes*, so it was
fine. The daily forecaster used *threads* and crashed with a segmentation fault. The fix is a lock (`_NC_LOCK`) around
parsing only: downloads stay parallel, parsing is one-at-a-time and takes ~20 ms.

## 2.5 The domain and the grid maths
`src/kadalcast/config.py` defines the domain 0.125–27.875°N, 50.125–77.875°E. The index of a latitude on the 0.25°
grid is `round((lat + 89.875) / 0.25)`. That gives 112 × 112 cells, of which **9,145** are ocean. Named sub-regions
(Karnataka shelf 12.5–15.5°N × 72.5–75°E, Kerala coast, Lakshadweep, North Arabian Sea) and **20 harbour sites** are also
defined there. Every site has an English name, a Kannada name and coordinates. Forecasts use the **nearest ocean
cell** (`nearest_cell()`), because a harbour's own cell is often classed as land.

## 2.6 Climate indices from the same data
Two global climate modes shape Arabian Sea temperatures:

* **ENSO** (El Niño–Southern Oscillation), measured by the **Niño-3.4** box (5°S–5°N, 170°W–120°W). El Niño years tend
  to warm the Arabian Sea a few months later.
* **IOD** (Indian Ocean Dipole), measured by the **DMI** = west box (10°S–10°N, 50–70°E) minus east box
  (10°S–0°, 90–110°E).

They are computed from the global field *before* cutting, as cosine-latitude-weighted means (`_box_mean()`). This
saves downloading any separate index dataset. **Validation:** the computed Niño-3.4 peaks at +2.4 °C (1997–98) and
the La Niña minimum at −1.4 °C (2010–11), close to NOAA's official values. In 2026 it reads ≈ +3.8 °C (against the
fixed 1983–2012 baseline, which reads higher than NOAA's moving-baseline ONI), a very strong El Niño.

## 2.7 The analysis cube
`src/kadalcast/data/build.py` joins the shards into one **xarray** dataset (`data/processed/cube.nc`, 683 MB):

| variable | shape | meaning |
|---|---|---|
| `sst` | (16423, 112, 112) | SST, °C |
| `ssta` | same | anomaly vs the day-of-year climatology (Chapter 3) |
| `mhw` | same, int8 | Hobday category on heatwave days (0 = none … 4 = extreme) |
| `nino34`, `dmi` | (16423,) | daily climate-index anomalies |

It also checks the time axis has no gaps (and interpolates any missing day), and writes the climatology to
`artifacts/climatology.npz`. That file stores values as 16-bit integers in hundredths of a degree: exact to 0.01 °C and
only 5.9 MB, so it can live in the git repo.

## 2.8 Checkpoint
* Why stream instead of downloading files to disk?
* Why compute ENSO/IOD from the global field?
* What is the difference between a preliminary and a final OISST file, and why does the daily pipeline care?
