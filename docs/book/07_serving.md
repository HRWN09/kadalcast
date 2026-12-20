# Chapter 7: From model to service

## 7.1 ONNX: removing PyTorch from production
PyTorch is ~800 MB and needed only for *training*. `src/kadalcast/inference.py` exports each trained network to
**ONNX** (Open Neural Network Exchange, a portable graph format) and checks that ONNX and PyTorch outputs match to
< 1e-6. Production then runs on **ONNX Runtime**: a small library, no GPU, works on any laptop and inside GitHub
Actions. `Forecaster` loads all deployed members (`artifacts/kadalcast_unet_m*.onnx`) and combines them.
`KADALCAST_THREADS` limits CPU threads on weak machines.

## 7.2 The daily forecast (`src/kadalcast/forecast.py → run()`)
1. **Sync the day cache** (`daycache.sync()`): list the newest files on AWS, download only the days not already cached
   (and re-download days that were preliminary and are now final). Network errors are *recorded, never raised*.
2. **Assemble a 90-day window** (`assemble_window()`): gaps of ≤ 3 days are linearly interpolated. A longer gap raises
   `InsufficientData`, and the previous forecast is then kept and marked **stale** (`_mark_stale()`).
3. **Anomalies and indices**: subtract the stored climatology, and compute Niño-3.4 and DMI anomalies from the stored daily
   index climatology (`artifacts/index_climatology.json`).
4. **Inputs → ensemble → probabilities**: μ, σ, P(heatwave), P(Strong), P(Alert), P(Warning) for 28 leads.
5. **Current state**: Hobday detection over the 90-day window tells whether each cell is *in* a heatwave today, and
   at which category and level.
6. **Summaries**: per region (fraction in heatwave now, mean probability per lead) and per harbour (today's SST,
   anomaly, threshold, level, and 28-day probability curves).
7. **Bulletins** (`bulletin.py`) in English and Kannada.
8. **Write**: `latest.json`, `latest_grids.npz` (float16 maps), `outlook.png`, `now.png`, plus an archive copy per day
   (a public track record).

Flags: `--offline` forecasts from the cache without any network call. Status says `fresh` if data is ≤ 3 days old,
otherwise `stale`, with a reason.

## 7.3 The day cache (`src/kadalcast/daycache.py`)
Why it exists: a fisheries office or a college lab might have slow, unreliable internet. Re-downloading 90 days
(137 MB) every morning would be impossible there. With the cache, each daily run downloads **one new file (~1.6 MB)**.
The cache keeps the domain cut-out only (≈ 14 KB per day, 1.2 MB for 90 days) and prunes days older than 120.

## 7.4 SMS-length bulletins (`src/kadalcast/bulletin.py`)
Shared phones and forwarded messages are how information travels in harbours. Each site gets:

* **English, ≤ 160 characters, GSM-7 only.** GSM-7 is the 7-bit SMS alphabet. One non-GSM character (even "°") forces
  the whole SMS into UCS-2, which fits only 70 characters, so the text writes "29.2C" without the degree sign.
* **Kannada, ≤ 140 characters**, i.e. at most 2 Unicode SMS segments.

Weekly chances are the *mean daily probability over the week*, exactly as the app shows, so the text and the screen
never disagree. (They briefly did during development: the field test screenshots revealed it.)

## 7.5 The REST API (`src/kadalcast/api/app.py`, FastAPI)
| Endpoint | Purpose |
|---|---|
| `/health` | is a forecast available, and of which date |
| `/forecast/latest` | everything |
| `/forecast/site/{id}`, `/sites` | one harbour, or the list of 20 |
| `/forecast/point?lat=&lon=` | any ocean point |
| `/forecast/region/{name}` | regional summary |
| `/forecast/grid?lead=&field=` | a map as JSON |
| `/bulletin/{id}?lang=kn` | SMS text |
| `/history/events/{region}` | observed heatwaves since 1982 |
| `/model/metrics` | test scores |
| `POST /forecast/refresh` | pull new data and re-forecast |

The API only reads files written once a day, so it is **stateless**: run more workers or containers to scale. Load
test: 468 requests/s, 0 errors, p95 190 ms on 2 workers.

## 7.6 Front ends
* **Phone app** (`site/index.html`), Chapter 8.
* **Detailed page** (`site/details.html`): maps, regional curves, site chart, history and skill figures, for analysts.
* **Streamlit dashboard** (`dashboard/app.py`): interactive map with a lead slider, site explorer, 45-year history,
  model skill.

## 7.7 Automation: GitHub Actions
* `ci.yml`: on every push, lint (ruff), unit and integration tests (pytest), build the site, and run the **phone field
  test** on an emulated 2G/3G/offline device.
* `forecast.yml`: every day at 10:17 IST, restore the day cache, forecast, build the site with Workbox, commit the
  forecast archive, and deploy to **GitHub Pages**. The cost is zero.

## 7.8 Checkpoint
* Why ONNX for serving?
* Walk through what happens if the internet is down at 10:17 IST.
* Why does a degree sign matter in an SMS?
