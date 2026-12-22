# 🌊 KadalCast: marine-heatwave early warning for the Arabian Sea & Karnataka coast

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)
[![Daily forecast](../../actions/workflows/forecast.yml/badge.svg)](../../actions/workflows/forecast.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

*Kadal* (ಕಡಲು) means *sea*. KadalCast streams **45 years of NOAA satellite sea-surface temperature**
(16,423 daily global fields, 1982 → Dec 2026). It detects every marine heatwave (MHW) using the
standard Hobday et al. definition, and a **probabilistic U-Net** forecasts the chance of heatwave
conditions for every 25 km cell of the Arabian Sea **1–28 days ahead**. It runs itself every day in GitHub
Actions and publishes a live outlook.

<p align="center"><img src="docs/screenshots/showcase_intro.webp" width="96%" alt="The KadalCast website opening: water runs off the lens, a block of the Arabian Sea rises, and heat spreads across it from Malpe"></p>

**The website** is one flight over the live forecast. A block of the Arabian Sea rises out of dark water with the real
Western Ghats behind it and the real seabed along its cut sides, and the heat catches at Malpe and spreads. Scrolling
flies you down to the harbour lights, up over the basin while 28 days of forecast pass, and in to one harbour. The
controls are liquid glass that truly bends the sea behind it. Below are all 20 harbours with SMS bulletins, 45 years of
heatwaves and the model's test scores. Budget phones, slow networks, data-saver mode and offline visits never download
any of this: a 1 KB check sends them to the 10.6 KB **KadalCast Lite** app ([details](#the-website-and-how-it-stays-light)).

<p align="center"><img src="docs/figures/mhw_days_per_year.png" width="88%" alt="Marine-heatwave days per year in the Arabian Sea and on the Karnataka shelf, 1982 to 2026"></p>

## In plain terms
* **The problem:** the sea off Karnataka now spends ~4 months a year in "heatwave" conditions, up from ~2 weeks in the
  1980s. Heatwaves push sardine and mackerel away from usual grounds and bleach coral, and nobody publishes an open
  multi-week forecast for the harbours that depend on them.
* **What KadalCast does:** every day it pulls fresh NOAA satellite sea temperatures and gives each of **20 west-coast
  harbours and reefs** (Porbandar to Vizhinjam, plus Lakshadweep) a chance of heatwave conditions for each of the next 4 weeks, in
  **Kannada and English**, with an SMS-length bulletin to forward.
* **Does it work?** On 2019–2026 data it never saw, its 2-week forecasts are clearly better than every benchmark
  (Brier skill 0.44 vs 0.30 for LightGBM and 0.10 for "assume today continues"), and its probabilities are well calibrated.
* **Does it work for real users?** The phone app loads in **3 s on 2G** on an emulated budget phone, uses **10.6 KB**,
  opens **fully offline**, and still shows the forecast with JavaScript disabled. The daily data update needs only
  **1.6 MB** and survives dropped connections. See [`docs/FIELD_READINESS.md`](docs/FIELD_READINESS.md).
* **Is it new?** No comparable student or open-source project was found. INCOIS (the government ocean service)
  publishes heatwave *monitoring* and fishing-zone advisories. KadalCast adds open, verified *4-week forecasts* and
  is designed to complement INCOIS, not replace it.

## Built for the field: offline-first, low-end phones, weak networks
<p align="center"><img src="docs/field/lite_screens.png" width="95%" alt="KadalCast Lite on an emulated budget phone: English on 2G, Kannada offline, offline banner, and with JavaScript disabled"></p>

| Measured on an emulated budget Android phone (CPU 6× slower) | Result |
|---|---|
| 2G / EDGE (250 kbps, 800 ms RTT): forecast on screen | **3.0 s**, 10.6 KB, 3 requests |
| Repeat visit on 2G | **0.44 s, 0 bytes** |
| Fully offline (server down, device offline) | ✅ opens in 0.24 s, all 20 harbours, offline banner |
| "Lie-fi" (forecast request hangs 60 s) | ✅ usable in 0.33 s from the saved copy |
| JavaScript disabled | ✅ pre-rendered harbour table |
| 3D site opened on a 2 GB phone, in data-saver mode or on slow 3G | ✅ sent to Lite in < 0.1 s, 3D bundle never downloaded |
| Daily pipeline update / on 2G / with 25% dropped connections | 1.6 MB / 52 s / 90 of 90 days fetched |
| Forecast on 1 CPU core, 1 thread | 2.6 s, 375 MB RAM |
| REST API, 64 concurrent clients | 468 req/s, 0 errors, p95 190 ms |

How: a 32 KB (uncompressed) progressive web app with a **Workbox** service worker (precached shell, network-first data with a 4 s
timeout), `localStorage` backup, ES5 JavaScript for old browsers, a server-rendered fallback table, Kannada/English UI,
and SMS-length bulletins (English ≤ 160 GSM-7 characters, Kannada ≤ 140). The pipeline keeps a 1.2 MB rolling cache of
daily satellite cut-outs, so it never needs a big download or a good connection once set up.

## Why this matters
Marine heatwaves are prolonged spells of anomalously warm sea water. Along India's west coast they are linked to
shifts and crashes in the **oil sardine and mackerel** fishery that Malpe, Mangaluru and Kochi depend on, and they
bleach corals at **Netrani Island** (Karnataka's only coral patch) and the **Lakshadweep** atolls. Koul et al. (2023,
*GRL*) argued that timely Arabian Sea MHW prediction would let the oil-sardine fishery take precautions. KadalCast
is an open, reproducible, end-to-end system that does this.

### Headline findings
* **Marine heatwaves on the Karnataka shelf have increased about tenfold:** from ~13 MHW days per year (1982–1991) to
  **~133 per year (2017–2026)**, a trend of +34 days/yr per decade. The whole Arabian Sea went from 13 to 108 days per year.
* **2026 is the record:** a *Severe* heatwave began on the Karnataka shelf on 16 Apr 2026 and was still running on
  18 Dec 2026 (**247 days**, peak +2.2 °C). It coincides with a very strong El Niño (Niño-3.4 ≈ +3.8 °C on the fixed
  1983–2012 baseline, which reads higher than NOAA's ONI).
* **The model forecasts this skilfully:** 14 days ahead, KadalCast's Brier skill score is **0.44** vs 0.30 for
  LightGBM and 0.23 for a damped-persistence model. At 28 days, persistence has *no* skill (−0.05) while
  KadalCast keeps **0.38**. Probabilities are well calibrated (see reliability diagram).

<p align="center"><img src="docs/figures/karnataka_mhw_calendar.png" width="80%" alt="Every marine-heatwave day on the Karnataka shelf since 1982 by Hobday category"></p>


## The website and how it stays light
<p align="center"><img src="docs/screenshots/showcase_hero.webp" width="96%" alt="KadalCast hero: the 14-day forecast as a glowing block of sea with liquid-glass controls"></p>

| Right now, off Karnataka | The next 28 days | Your harbour |
|---|---|---|
| <img src="docs/screenshots/showcase_now.webp" width="300" alt="Glass numerals reading 247 days over a red sea at dawn"> | <img src="docs/screenshots/showcase_month.webp" width="300" alt="The basin from above on day 17"> | <img src="docs/screenshots/showcase_harbour.webp" width="300" alt="Malpe's light with a glass card of its four-week chances"> |

| Harbours, daily outlook and SMS | 45 years of heatwaves | Does it work? | On a phone |
|---|---|---|---|
| <img src="docs/screenshots/showcase_harbours.webp" width="230"> | <img src="docs/screenshots/showcase_history.webp" width="230"> | <img src="docs/screenshots/showcase_skill.webp" width="230"> | <img src="docs/screenshots/showcase_mobile.webp" width="120"> |

* **Stack:** React 19, Vite 8, TypeScript and plain three.js with hand-written GLSL (`showcase/src/sea/`). No 3D wrapper
  and no animation library.
* **What is data and what is light.** Colour is the chance of heatwave conditions and height is the temperature
  anomaly, for every 25 km cell and every day. Each spark belongs to one real cell and glows only while that cell's
  chance beats its own random draw, so an 80% sea has 80% of its sparks alight. Coastline, mountains and seabed come from
  public elevation data (`scripts/build_relief.py`, 86 KB). Ripples, dawn and reflections are decoration and never move
  a data value; the picture is lightly smoothed, while tooltips, labels and charts read the exact numbers.
* **Liquid glass.** The scene is rendered to a texture, then a final pass bends it through every glass control: real
  refraction at a rounded lip, slight colour splitting, frosted centres, water beads, a dent under the pointer. The big
  numerals are lenses too. Controls are ordinary HTML buttons and a range slider on top, so keyboard and screen readers
  work; without WebGL the same controls fall back to CSS glass.
* **One day clock.** The scroll, the play button, the slider and the arrow keys all drive the same forecast day. React
  redraws the sections below only once the day settles, so scrubbing stays smooth.
* **It looks after the machine.** Picture quality starts from the graphics chip and steps down if frames run slow;
  drawing stops off-screen. With *reduce motion* set there is no flight: one still scene, the facts as text, and no
  drawing at all while idle.
* **The low-end gate:** a 1 KB inline script runs before anything else. It sends a visitor to `/lite/` when the phone
  reports ≤ 2 GB of memory, data-saver mode, a 2G/3G connection, no WebGL, an old browser, or no network, and
  JavaScript being off does the same through `<noscript>`. The field test checks these cases land on Lite in about 0.1 s
  without loading the 3D code. "Low-data version" in the header and `?lite=1` / `?full=1` switch by hand.
* **Cost on a good connection:** text on screen in about 0.7 s, 0.72 MB over 17 requests for the
  whole 3D site. The 3D code (150 KB compressed) loads only after the page is readable.

| KadalCast Lite (English, 2G) | KadalCast Lite (Kannada) | Analyst dashboard (Streamlit) | Dashboard: model skill & audit |
|---|---|---|---|
| <img src="docs/screenshots/phone_en.png" width="200"> | <img src="docs/screenshots/phone_kn.png" width="200"> | <img src="docs/screenshots/dashboard_live_outlook.png" width="260"> | <img src="docs/screenshots/dashboard_model_skill.png" width="260"> |

## Results on the held-out test period
Test period: **1 Mar 2019 → 20 Nov 2026, 2,822 daily forecasts × 28 leads × 9,145 cells**. No test data was used
for training, early stopping or model selection. During this period the cells were in MHW conditions 36% of the time
across the Arabian Sea and 47% on the Karnataka shelf, against 10% by construction in the 1983–2012 baseline. That is a
large climate shift the models must cope with.

#### Whole Arabian Sea (9,145 cells)

| Model | RMSE d7 | RMSE d14 | RMSE d28 | Brier skill d7 | Brier skill d14 | Brier skill d28 | AUC d14 | CRPS d14 |
|---|---|---|---|---|---|---|---|---|
| **KadalCast U-Net ensemble** | **0.46 °C** | **0.53 °C** | **0.59 °C** | **0.516** | **0.437** | **0.378** | **0.812** | **0.284** |
| LightGBM (26 features) | 0.49 °C | 0.59 °C | 0.65 °C | 0.442 | 0.303 | 0.244 | 0.784 | 0.324 |
| Damped persistence (AR-1) | 0.57 °C | 0.68 °C | 0.76 °C | 0.350 | 0.228 | 0.145 | 0.775 | 0.380 |
| Persistence | 0.50 °C | 0.62 °C | 0.73 °C | 0.291 | 0.105 | −0.052 | 0.710 | – |
| Climatology | 0.91 °C | 0.91 °C | 0.91 °C | 0 | 0 | 0 | 0.545 | 0.524 |

#### Karnataka coastal shelf

| Model | RMSE d7 | RMSE d14 | RMSE d28 | Brier skill d7 | Brier skill d14 | Brier skill d28 | AUC d14 | CRPS d14 |
|---|---|---|---|---|---|---|---|---|
| **KadalCast U-Net ensemble** | **0.42 °C** | **0.47 °C** | **0.52 °C** | **0.558** | **0.486** | **0.430** | **0.805** | **0.267** |
| LightGBM (26 features) | 0.44 °C | 0.55 °C | 0.61 °C | 0.508 | 0.345 | 0.281 | 0.770 | 0.310 |
| Damped persistence (AR-1) | 0.56 °C | 0.70 °C | 0.76 °C | 0.375 | 0.215 | 0.146 | 0.767 | 0.406 |
| Persistence | 0.44 °C | 0.54 °C | 0.62 °C | 0.418 | 0.242 | 0.092 | 0.709 | – |
| Climatology | 0.93 °C | 0.93 °C | 0.94 °C | 0 | 0 | 0 | 0.507 | 0.565 |

*Brier skill* is relative to the training-period climatological frequency (higher is better; 0 = no skill). *CRPS*
is the continuous ranked probability score of the Gaussian anomaly forecast (lower is better). At day 1, LightGBM is
marginally better on Brier skill (0.829 vs 0.810); from day 3 onward the U-Net leads on every metric.

<p align="center"><img src="docs/figures/skill_vs_lead.png" width="90%" alt="Skill versus forecast lead for all models on the 2019 to 2026 test period"></p>
<p align="center"><img src="docs/figures/reliability.png" width="90%" alt="Reliability diagrams at day 7, 14 and 28"></p>
<p align="center"><img src="docs/figures/karnataka_test_forecasts.png" width="90%" alt="Karnataka shelf: forecast probability issued 14 and 28 days earlier versus observed share of the shelf in MHW conditions"></p>
<p align="center"><img src="docs/figures/case_study.png" width="95%" alt="Case study: forecast issued 14 days before onset of the April 2026 Karnataka-shelf marine heatwave"></p>

#### Weakness audit (`python -m kadalcast.diagnostics`)
| Check | Finding |
|---|---|
| Recalibration (isotonic, fitted on 2015–18, scored on 2019–26) | Brier −0.6% (Arabian Sea), −3.0% (Karnataka shelf), AUC unchanged → **deployed** |
| Skill by year | Day-14 Brier skill positive in **every** test year (0.17–0.59), always above damped persistence; persistence negative in 5 of 8 years |
| Skill by season | Hardest in **May–Aug (monsoon)**: 0.31–0.42; best Nov–Jan: 0.45–0.62 |
| Heatwave **onsets** (39 on the Karnataka shelf) | The clearest weakness: onset-vs-quiet AUC 0.71 at 7 days (persistence 0.63). At a 30% warning bar it catches 59% of onsets 7 days ahead (false-alarm ratio 0.28); at 50% only 13%. |
| Where | Day-14 skill positive in **100% of ocean cells** (worst 10% > 0.32) |
| What it relies on | SST-anomaly history dominates; ENSO/IOD importance grows with lead (1.4% → 4.6%) |

<p align="center"><img src="docs/figures/diag_onsets.png" width="90%" alt="Onset detection on the Karnataka shelf"></p>
<p align="center"><img src="docs/figures/diag_skill_by_month.png" width="70%" alt="Skill by month"></p>

#### Ablation: the ensemble (test period, Arabian Sea, averaged over leads 1–28)
| Variant | Mean RMSE | Mean Brier skill | Mean CRPS | Mean AUC |
|---|---|---|---|---|
| Member 1: U-Net, no augmentation | 0.507 °C | 0.459 | 0.272 | **0.828** |
| Member 2: U-Net + climate-shift augmentation | 0.508 °C | 0.463 | 0.271 | 0.818 |
| **2-member ensemble (deployed)** | **0.500 °C** | **0.472** | **0.267** | 0.827 |

The ensemble was chosen on the 2015–2018 *validation* years before the test set was scored, and the test set
confirms it. Climate-shift augmentation on its own does not beat the plain model, but it makes a usefully different
ensemble member.

<p align="center"><img src="docs/figures/mhw_trend_maps.png" width="90%" alt="Maps of recent mean MHW days and their trend"></p>


## How it works

```mermaid
flowchart LR
  A["NOAA OISST v2.1<br/>AWS Open Data<br/>16,423 daily global files"] -->|stream + subset<br/>no raw files kept| B["Arabian Sea cube<br/>0–28°N, 50–78°E @0.25°<br/>+ Niño-3.4 / IOD indices"]
  B --> C["Hobday climatology<br/>1983–2012 baseline<br/>90th-pct threshold"]
  C --> D["MHW detection<br/>events + categories<br/>1982–2026"]
  C --> E["Features<br/>24 channels"]
  E --> F["Probabilistic U-Net<br/>μ, σ for 28 leads"]
  E --> G["Benchmarks<br/>persistence · damped<br/>persistence · LightGBM"]
  F --> H["ONNX"]
  H --> I["Daily GitHub Action<br/>forecast + archive"]
  I --> J["GitHub Pages site"]
  H --> K["FastAPI"]
  H --> L["Streamlit dashboard"]
```

| Stage | What happens | Code |
|---|---|---|
| Ingest | Lists the NOAA OISST bucket on AWS, streams each daily global netCDF into memory, cuts the 112×112 domain, computes ENSO (Niño-3.4) and IOD box means from the global field. 45 yearly shards in ~7 min. | `src/kadalcast/data/oisst.py` |
| Climatology & detection | Hobday et al. (2016): 11-day window, 31-day smoothing, 90th percentile on a fixed 1983–2012 baseline. Events ≥5 days, gaps ≤2 days merged. Hobday (2018) categories. | `src/kadalcast/mhw/` |
| Climate analysis | Trends, maps, per-region event catalogues (Karnataka, Kerala, Lakshadweep, N. Arabian Sea). | `src/kadalcast/analysis.py` |
| Model | Two-member ensemble of U-Nets (2.0 M params each) predicting a Gaussian (μ, σ) per cell and lead. μ is a learnable damped persistence plus a learned correction. The loss is Gaussian NLL plus BCE on the analytic exceedance probability. Climate-shift augmentation makes it robust to the warming trend. | `src/kadalcast/models/unet.py`, `train.py` |
| Benchmarks | Climatology, persistence, damped persistence (AR(1) per cell/lead/month), LightGBM (26 features, regressor + classifier per lead). | `models/baselines.py`, `models/gbm.py` |
| Verification | RMSE, anomaly correlation, Brier skill, ROC-AUC, CSI/SEDI, CRPS, reliability, computed with streaming accumulators over ~700 M forecasts per model. | `metrics.py`, `evaluate.py`, `report.py` |
| Serving | ONNX Runtime inference (no PyTorch), live forecast in ~10 s, FastAPI, Streamlit, static site, daily GitHub Action. | `forecast.py`, `api/`, `dashboard/`, `site.py` |
| Web | React + Vite + three.js website (scroll-flown 3D forecast, refracting glass, real terrain and seabed, SVG charts) with a low-end gate to Lite. | `showcase/`, `showcase_data.py`, `scripts/build_relief.py` |
| Field delivery | Offline-first PWA (Workbox), Kannada/English, SMS bulletins, rolling day cache with offline/stale fallback, field tests on emulated 2G/3G/offline. | `web/`, `daycache.py`, `bulletin.py`, `field/` |

## Quick start on your laptop
> Step-by-step for **Windows** (PowerShell) and macOS/Linux, including running the phone app on your own phone:
> [`docs/SETUP_LAPTOP.md`](docs/SETUP_LAPTOP.md)


```bash
git clone https://github.com/<you>/kadalcast.git && cd kadalcast
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -e ".[dashboard,dev]"       # runtime only, no PyTorch needed

python -m kadalcast.forecast            # fetch the newest NOAA days and issue a fresh 4-week outlook (~10 s; --offline works too)
(cd showcase && npm ci && npm run build) # optional: the 3D website (needs Node 20+); skip it and / opens Lite
python -m kadalcast.site                # build the website, Lite phone app and detailed page into site/
python field/serve.py site 8080         # open http://127.0.0.1:8080 (try it, then switch your network off)
streamlit run dashboard/app.py          # dashboard  -> http://localhost:8501
uvicorn kadalcast.api.app:app --reload  # REST API   -> http://127.0.0.1:8000/docs
pytest -q                               # 26 tests, run offline
```

The trained model, climatology, LightGBM models, event catalogues, metrics and a forecast are committed, so the
dashboard and API work straight after cloning, even offline. Docker: `docker compose up` (API on :8000, dashboard on :8501).

### Reproduce everything from scratch
```bash
pip install -e ".[train,dashboard,dev]" && npm ci   # npm: Workbox for the service worker
make data       # ~7 min: stream 16,423 daily files from AWS (≈25 GB transferred, 220 MB kept)
make cube       # ~4 min: analysis cube, Hobday climatology, MHW detection
make analysis   # climate figures + event catalogues
make train      # two U-Net members on CPU (~2 h each on 4 cores; resumable with --resume)
make gbm export evaluate figures forecast site
```

### Turn on the live website (one time)
In the GitHub repo: **Settings → Pages → Source: GitHub Actions**, then **Actions → Daily forecast → Run workflow**.
After that, it runs every day at 10:17 IST and appends each forecast to `forecast_out/archive/`, building a
public, verifiable track record.

## REST API
| Endpoint | Returns |
|---|---|
| `GET /forecast/latest` | Full outlook: regions, named sites, climate indices |
| `GET /forecast/point?lat=13.35&lon=74.65` | 28-day anomaly mean/sd, P(MHW), P(Strong+) at the nearest ocean cell |
| `GET /forecast/site/malpe` | Harbour forecast incl. INCOIS-style Watch/Alert/Warning chances (see `GET /sites` for all 20) |
| `GET /bulletin/malpe?lang=kn` | SMS-length bulletin (English or Kannada) |
| `GET /forecast/region/karnataka_coast` | Regional probabilities and area fractions by lead |
| `GET /forecast/grid?lead=14&field=p_mhw&stride=2` | Gridded field (JSON) |
| `GET /forecast/map.png?kind=outlook` | Outlook map |
| `GET /history/events/karnataka_coast` | Observed MHW events since 1982 |
| `GET /model/metrics` | Test-period verification |
| `POST /forecast/refresh` | Pull the newest satellite data and re-forecast |

## Repository layout
```
src/kadalcast/
  data/oisst.py        AWS ingest (streaming, parallel, resumable)
  data/build.py        cube + climatology + MHW products
  mhw/                 Hobday climatology, event detection, categories
  features.py          24-channel model inputs (shared by training and live inference)
  models/              U-Net, statistical baselines, LightGBM
  train.py evaluate.py report.py metrics.py inference.py
  forecast.py          operational pipeline     site.py  static site
  api/app.py           FastAPI
dashboard/app.py       Streamlit
src/kadalcast/web/     offline-first phone app (HTML, ES5 JS, Workbox config, manifest, icons)
src/kadalcast/daycache.py  bulletin.py   weak-connectivity pipeline + SMS bulletins
field/                 field tests: emulated 2G/3G/offline phone, flaky network, 1-core run, API load
artifacts/             trained models (PyTorch + ONNX), climatology, metrics, event catalogues
forecast_out/          latest forecast + daily archive
docs/                  figures, model card, research notes, interview prep
```

## Limitations
Surface-only predictors (no ocean heat content, no atmospheric forecast), so skill fades by week 4. The target is
daily threshold exceedance (MHW *conditions*). The latest ~2 weeks of OISST are preliminary. This is a research and
educational system, not an official warning: see INCOIS for operational ocean advisories in India.
More in [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md).

## Data & references
* **Data:** NOAA OISST v2.1, Huang et al. (2021), *J. Climate* 34, 2923–2939, via the
  [AWS Open Data registry](https://registry.opendata.aws/noaa-cdr-oceanic/).
* **Terrain and seabed (website only):** [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) on AWS Open Data (Mapzen/Tilezen), which combine
  SRTM and GMTED2010 land heights (USGS) with NOAA ETOPO1 bathymetry.
* Hobday et al. (2016) *Prog. Oceanogr.* 141, 227–238; Hobday et al. (2018) *Oceanography* 31(2).
* Koul et al. (2023) *GRL*, Arabian Sea MHW predictability; Howard et al. (2026) *Environmental Data Science*, U-Net MHW forecasts for the Indian Ocean.
* **The KadalCast Book** (learn how every part works): [`docs/book/`](docs/book/00_contents.md) · PDF: [`docs/KadalCast_Book.pdf`](docs/KadalCast_Book.pdf)
* Project selection notes and uniqueness check: [`docs/PROJECT_RESEARCH.md`](docs/PROJECT_RESEARCH.md).
* Field-readiness measurements: [`docs/FIELD_READINESS.md`](docs/FIELD_READINESS.md).
* INCOIS [marine heatwave bulletins](https://incois.gov.in/site/mhw_bulletin.jsp) (official monitoring; follow these for advisories).

## License
MIT. NOAA OISST data are in the public domain.
