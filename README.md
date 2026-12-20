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

<p align="center"><img src="docs/figures/mhw_days_per_year.png" width="88%" alt="Marine-heatwave days per year in the Arabian Sea and on the Karnataka shelf, 1982 to 2026"></p>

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

## Quick start on your laptop

```bash
git clone https://github.com/<you>/kadalcast.git && cd kadalcast
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -e ".[dashboard,dev]"       # runtime only, no PyTorch needed

python -m kadalcast.forecast            # fetch the newest NOAA days and issue a fresh 4-week outlook (~10-30 s)
streamlit run dashboard/app.py          # dashboard  -> http://localhost:8501
uvicorn kadalcast.api.app:app --reload  # REST API   -> http://127.0.0.1:8000/docs
pytest -q                               # 14 tests, run offline
```

The trained model, climatology, LightGBM models, event catalogues, metrics and a forecast are committed, so the
dashboard and API work straight after cloning, even offline. Docker: `docker compose up` (API on :8000, dashboard on :8501).

### Reproduce everything from scratch
```bash
pip install -e ".[train,dashboard,dev]"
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
* Hobday et al. (2016) *Prog. Oceanogr.* 141, 227–238; Hobday et al. (2018) *Oceanography* 31(2).
* Koul et al. (2023) *GRL*, Arabian Sea MHW predictability; Howard et al. (2026) *Environmental Data Science*, U-Net MHW forecasts for the Indian Ocean.
* Project selection notes: [`docs/PROJECT_RESEARCH.md`](docs/PROJECT_RESEARCH.md).

## License
MIT. NOAA OISST data are in the public domain.
