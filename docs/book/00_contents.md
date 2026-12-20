# The KadalCast Book
### How a marine-heatwave early-warning system is built, from satellite bytes to a phone in a fishing harbour

*Written from the actual code, data and results in this repository (December 2026).*

---

## How to read this book
Each chapter answers three questions: **what** a part of the system is, **why** it was designed that way, and
**how** it works in the code, with the exact file and function to open next to it. Formulas are kept
to the minimum you need to explain the project in a viva or an interview. Read the chapters in order the first time.
Later, use the glossary (Chapter 11) and the viva questions (Chapter 10) for revision.

A good way to study: keep the repo open, and when a chapter names a file (for example
`src/kadalcast/mhw/detect.py`), open it and read the function while you read the explanation.

## Contents
1. **The problem**: oceans, marine heatwaves, why the Karnataka coast, and what "forecasting" means here
2. **The data**: NOAA OISST, netCDF, grids, AWS Open Data, and how 25 GB becomes 220 MB
3. **Defining a heatwave**: climatology, percentiles, the Hobday algorithm, and the 45-year findings
4. **Forecasting as a machine-learning problem**: issue dates, leads, inputs, targets, splits, leakage, baselines, LightGBM
5. **The deep-learning model**: CNNs, U-Net, probabilistic outputs, the loss, training, early stopping, augmentation, ensembles
6. **Is it any good?**: every metric explained, the results, and the weakness audit
7. **From model to service**: ONNX, the daily pipeline, the day cache, bulletins, the API, the dashboard, GitHub Actions
8. **Built for the field**: offline-first web apps, service workers, low-end phones, and how it was tested
9. **Engineering**: repository tour, tests, CI, Docker, reproducibility, and how to extend the project
10. **Viva and interview questions**: 40 questions with model answers, limitations and future work
11. **Glossary**

## The whole system on one page

```
 NOAA satellites + buoys + ships
        │  (NOAA builds one daily global SST map: OISST v2.1, 0.25°)
        ▼
 AWS Open Data bucket ──stream──►  data/oisst.py  ── cut Arabian Sea (112×112 cells) + ENSO/IOD indices
                                         │
                                         ▼
                              data/build.py: 45-year cube (16,423 days)
                                         │
              ┌──────────────────────────┼───────────────────────────┐
              ▼                          ▼                           ▼
    mhw/climatology.py          features.py (24 input         analysis.py
    mhw/detect.py               channels per day)             (trends, events,
    (Hobday heatwaves)                   │                      figures)
                                         ▼
                     train.py → U-Net members → inference.py → ONNX ensemble
                                         │
                     evaluate.py / diagnostics.py (is it good? where is it weak?)
                                         │
             daily: forecast.py (day cache, offline fallback, bulletins)
                    ┌──────────────┬──────────────┬───────────────┐
                    ▼              ▼              ▼               ▼
               phone app      detailed page   FastAPI         Streamlit
             (offline-first)   (analysts)    (integrators)    (dashboard)
```

## Key numbers to remember
| | |
|---|---|
| Data | 16,423 daily satellite fields, 1 Jan 1982 to 18 Dec 2026 |
| Domain | Arabian Sea, 0–28°N × 50–78°E, 0.25° cells (≈ 25 km), 9,145 ocean cells |
| Finding | Karnataka shelf: ~13 heatwave days/yr (1982–91) → ~133 days/yr (2017–26) |
| Model | 2-member ensemble of probabilistic U-Nets, 2.0 M parameters each |
| Test period | 1 Mar 2019 → 20 Nov 2026, 2,822 daily forecasts never seen in training |
| Headline skill | Day-14 Brier skill 0.44 (LightGBM 0.30, damped persistence 0.23, persistence 0.10) |
| Phone app | 10.6 KB first load, 3 s on 2G (emulated budget phone), works fully offline |
| Daily update | ~1.6 MB download, ~3 s forecast on one CPU core |
