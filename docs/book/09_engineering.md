# Chapter 9: Engineering

## 9.1 Repository tour
```
src/kadalcast/
  config.py          domain, regions, 20 harbours (EN + Kannada), splits, model settings, INCOIS levels
  data/oisst.py      list + stream NOAA files from AWS; cut domain; climate-index boxes
  data/build.py      45-year cube, climatology (int16), MHW categories, index climatology
  mhw/               climatology.py (Hobday thresholds), detect.py (events, categories)
  analysis.py        45-year trends, maps, event catalogues, figures
  features.py        Cube: the 24 input channels + targets (shared by training and serving)
  models/            unet.py (probabilistic U-Net, loss), baselines.py, gbm.py (LightGBM)
  train.py           training loop, early stopping, resume, climate-shift augmentation
  inference.py       ONNX export + Forecaster (ensemble, mixtures)
  metrics.py         streaming verification (RMSE, ACC, Brier, AUC, CSI, SEDI, CRPS, reliability)
  evaluate.py        test-period scoring of all models  · report.py  skill figures
  diagnostics.py     weakness audit (calibration, by year/month, onsets, maps, importance)
  daycache.py        rolling day cache for weak connectivity
  forecast.py        daily operational run (offline/stale fallbacks)
  bulletin.py        SMS-length EN/KN bulletins
  site.py, web/      phone app (HTML, ES5 JS, Workbox config, manifest, icons) + detailed page
  api/app.py         FastAPI
dashboard/app.py     Streamlit
field/               field tests (phone emulation, pipeline under bad networks, API load)
tests/               25 pytest tests
artifacts/           models (PyTorch + ONNX), climatology, metrics, events, calibration
forecast_out/        latest forecast + daily archive
docs/                figures, this book, model card, field readiness, research notes, resume material
```

## 9.2 Tests (`tests/`, 25 tests, all offline)
| File | What it proves |
|---|---|
| `test_mhw.py` | 366-day calendar, event rules (min duration, gap merge order), categories, a synthetic series with an injected heatwave is detected |
| `test_metrics.py` | CRPS formula equals numerical integration; perfect forecasts score perfectly, random ones score like chance |
| `test_features_model.py` | input/target alignment (day *t* + 7 is really lead 7), the 90-day channel, U-Net shapes, the untrained model equals damped persistence |
| `test_forecast_api.py` | end to end: synthetic warming window → ONNX ensemble → forecast files → every API endpoint → static site (with a 60 KB first-load budget) |
| `test_dashboard.py` | the whole Streamlit dashboard runs headless with no exceptions (it caught a real crash in the Model-skill tab) |
| `test_portability.py` | every text read/write names UTF-8, so Kannada works on Windows (CI also runs the suite on Windows) |
| `test_workflows.py` | the GitHub Actions files parse and have the expected structure (a YAML error once stopped CI from running at all) |
| `test_resilience.py` | incremental sync downloads only new days, 30% dropped connections, 3-day gap interpolated and 4-day gap refused, no network at all, offline forecast plus stale fallback, SMS limits |

## 9.3 Continuous integration
`ci.yml` installs CPU-only PyTorch, runs **ruff** (lint) and **pytest**, then builds the site and runs the phone
field test (2G/3G/offline/no-JS). A pull request that breaks offline mode fails CI.

## 9.4 Reproducibility
* Every step is a command (`Makefile`): `make data cube analysis train gbm export evaluate figures forecast site`.
* Random seeds are fixed (42 and 7). The training history, checkpoints and all metrics are saved in `artifacts/`.
* Data comes from a public, versioned source. Re-running `make data` gives the same archive (except the newest
  preliminary days).
* Docker (`Dockerfile`, `docker-compose.yml`) packages the API and dashboard without PyTorch.

## 9.5 Configuration you might change
| Want to… | Change |
|---|---|
| add a harbour | add a line to `SITE_INFO` in `config.py` (English name, Kannada name, state, lat, lon) |
| change Watch/Alert/Warning offsets | `LEVELS` in `config.py` |
| use more threads / fewer | `KADALCAST_THREADS` |
| move the cache | `KADALCAST_CACHE` |
| serve a different forecast folder | `KADALCAST_FORECAST_DIR` |
| new region (e.g. Bay of Bengal) | new `Domain` + `REGIONS`, then `make data cube analysis train export evaluate` (retraining is needed) |

## 9.6 Scaling
* **Readers:** the phone app and detailed page are static files on a CDN (GitHub Pages), so the number of readers is
  effectively unlimited at zero cost.
* **API:** stateless reads of a daily file. Add workers or containers behind a load balancer.
* **Compute:** one forecast is ~3 s on one CPU core. Daily cost is negligible, and more regions scale linearly.
* **Data:** after the first run, 1.6 MB/day.

## 9.7 Checkpoint
* Which test would fail if someone changed the input lags but not the live forecaster?
* How would you add Bhatkal's neighbour Murdeshwar as a site?
