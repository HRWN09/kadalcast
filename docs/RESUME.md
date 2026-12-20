# Resume material for KadalCast

All numbers below come from `artifacts/metrics.json` and `artifacts/analysis_summary.json` in this repo, so you
can defend every one in an interview.

## Project line (pick one)
**KadalCast: AI Early-Warning System for Marine Heatwaves (Arabian Sea & Karnataka Coast)**
*Python, PyTorch, ONNX Runtime, LightGBM, xarray/netCDF, FastAPI, Streamlit, GitHub Actions, AWS Open Data* · [GitHub link] · [live site link]

## Bullets: full version (3–4 lines on the resume)
- Built an end-to-end **climate-AI forecasting system** that streams **45 years of NOAA satellite sea-surface
  temperature (16,400+ daily global fields, ~25 GB) from AWS Open Data** and detects every marine heatwave since 1982
  using the Hobday et al. scientific definition.
- Trained a **probabilistic U-Net ensemble** (PyTorch, CPU) that forecasts heatwave probability for **9,145 ocean
  cells, 1–28 days ahead**. On a held-out 2019–2026 test set it reached a **14-day Brier skill score of 0.44 vs 0.30
  for LightGBM** and cut RMSE **14–19% vs persistence** at 2–4-week leads, with well-calibrated probabilities.
- Designed a **climate-shift augmentation** and a **Gaussian-NLL + Brier-style hybrid loss** to handle the warming
  distribution shift. Verified with proper scoring rules (Brier, CRPS, ROC-AUC, reliability) over ~2,800 daily forecasts.
- Built an **offline-first progressive web app** for fishers (Workbox service worker, Kannada/English, SMS-length
  bulletins). Field-tested on an emulated budget phone: **3 s on 2G, 10.6 KB first load, opens fully offline**.
  The daily data update needs only 1.6 MB and survives 25% dropped connections.
- Deployed it as a **live service**: ONNX inference in ~7 s, a **FastAPI** REST API, a **Streamlit** dashboard, and a
  **daily GitHub Actions pipeline** that publishes forecasts to GitHub Pages. Found that Karnataka-coast heatwave days
  rose **~10× (13 → 133 days/yr)** since the 1980s.

## Bullets: compact version (2 lines)
- Built KadalCast, a marine-heatwave early-warning system for the Arabian Sea: streamed 45 yrs of NOAA satellite SST
  (16k+ files) from AWS, trained a probabilistic U-Net ensemble forecasting 1–28 days ahead for 9,145 grid cells.
- Beat LightGBM and statistical baselines on a held-out 2019–26 test (14-day Brier skill 0.44 vs 0.30); shipped an
  offline-first Kannada/English PWA (3 s on 2G, works offline) + FastAPI, updated daily by GitHub Actions.

## Skills this project evidences (for the skills section / ATS keywords)
Deep learning (U-Net, probabilistic regression, ensembles) · time-series and spatio-temporal forecasting ·
geospatial data (netCDF, xarray, gridded satellite data) · LightGBM / gradient boosting · model evaluation and
calibration · data pipelines on cloud object storage (AWS S3 Open Data) · ONNX model deployment · progressive web apps / service workers (Workbox) · offline-first design · FastAPI ·
Streamlit · CI/CD with GitHub Actions · Docker · pytest

## LinkedIn post (draft)
> Since the 1980s, marine heatwave days on the Karnataka coast have gone from ~13 a year to ~133 a year. In 2026,
> one heatwave has lasted 247 days and counting.
>
> I built **KadalCast** (*kadal* = sea), an open-source early-warning system for marine heatwaves in the Arabian Sea.
> It streams 45 years of NOAA satellite data from AWS, detects every heatwave since 1982, and uses a probabilistic
> deep-learning model to forecast heatwave risk up to 4 weeks ahead. It beats statistical and gradient-boosting
> baselines on a held-out 2019–2026 test set, and it updates itself every day.
>
> Marine heatwaves affect the oil sardine and mackerel fishery that coastal Karnataka and Kerala depend on, and they
> bleach corals at Netrani Island and Lakshadweep. Code, model and live forecast: [link]
>
> #MachineLearning #ClimateAI #DataScience #DeepLearning #Oceanography #Karnataka
