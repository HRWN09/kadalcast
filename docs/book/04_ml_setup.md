# Chapter 4: Forecasting as a machine-learning problem

## 4.1 One training example
An example is one **issue date** *t*:

* **Input x(t):** a stack of 24 maps (*channels*), each 112 × 112, describing the ocean up to day *t*.
* **Target y(t):** the next 28 days of SST anomaly maps, 28 × 112 × 112.
* **Threshold maps thr(t):** the threshold anomaly for each target day, used to judge heatwave conditions.

With daily issue dates from 1982 to 2026 there are about 16,000 examples. Each is large: it predicts 28 × 9,145 ≈
256,000 numbers.

## 4.2 The 24 input channels (`src/kadalcast/features.py`)
| Group | Channels | Why |
|---|---|---|
| SST-anomaly history | 12 frames: lags 0, 1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60 days | recent state, trend and movement of warm patches; dense near *t*, sparse further back |
| 90-day background | mean anomaly over the last 90 days | slowly varying "how warm is the basin lately" (the warming trend) |
| Threshold & climatology | threshold anomaly and climatology for day *t* | how hard it is to cross the heatwave line this season |
| Seasonality | sin and cos of day-of-year | a smooth, wrap-around season clock |
| Climate indices | Niño-3.4 and DMI, today and 30-day mean | remote drivers (ENSO, IOD) |
| Coordinates & mask | normalised lat, lon, ocean mask | lets the network know *where* it is |

Land cells are filled with 0. Scaling uses fixed constants (not fitted scalers), so the live forecaster needs nothing
extra. The **same** `Cube.inputs()` function builds inputs for training, evaluation and the live forecast, so it is
impossible for them to differ. This kind of mismatch, *training–serving skew*, is a classic production bug.

## 4.3 Splits and leakage
Climate data is a *time series*, so random splits would leak the future into training: a day in the test set would
have its neighbours, which are almost the same, in the training set. KadalCast uses **chronological** splits
(`config.SPLITS`):

| Split | Years | Used for |
|---|---|---|
| Train | Mar 1982 – Dec 2014 | fitting weights |
| Validation | Mar 2015 – Dec 2018 | early stopping, choosing between models, calibration |
| Test | Mar 2019 – Nov 2026 | **only** final scoring, used once |

A subtle leak was closed too. A training issue in late December 2014 has targets up to 28 days later, inside the
validation period. So training issues whose targets cross into validation are dropped (`train.py`). The test period is also
a **climate shift**: heatwave conditions occur 36% of the time in 2019–2026 (47% on the Karnataka shelf), against 10% by
construction in the baseline. A model that just memorised the past would fail here.

## 4.4 Baselines: what a model has to beat
A model is only interesting if it beats simple, honest alternatives (`src/kadalcast/models/baselines.py`):

* **Climatology:** anomaly = 0, and heatwave probability = how often heatwave conditions happened in that calendar month in
  the training years. It knows the season, nothing else.
* **Persistence:** "tomorrow = today". The anomaly stays the same. Very strong at day 1–3 because SST is slow.
* **Damped persistence:** today's anomaly multiplied by a factor *a(cell, lead, month)* < 1, fitted by least squares
  on training data, with Gaussian error σ. This is the classic "red-noise" or **AR(1)** statistical forecast, and fully
  probabilistic. It assumes anomalies decay towards zero. In a warming ocean they don't, and that is its weakness.

## 4.5 LightGBM: the strong tabular benchmark
**Gradient boosting** builds hundreds of small decision trees, each correcting the errors of the previous ones.
**LightGBM** is a fast implementation of it. `src/kadalcast/models/gbm.py` turns each (issue date, cell) into one row of
**26 features**: the 12 lagged anomalies at that cell, the 90-day mean, neighbourhood means of today's anomaly over 3 × 3 and
9 × 9 cells, the basin mean, the threshold for the target day, the climatology, the season, the climate indices, lat and lon.

For each of 6 leads (1, 3, 7, 14, 21, 28) it trains:
* a **regressor** for the anomaly, and
* a **classifier** for heatwave yes/no (it outputs a probability).

It uses about 1 M rows (every 3rd training day × 250 random cells), with early stopping on the validation years; the
whole run takes 6 minutes on 1 CPU thread. LightGBM is good at short leads but sees each cell almost in isolation. The
U-Net sees the whole map.

## 4.6 Checkpoint
* Why are the history lags uneven (0, 1, 2, 3, 5, 7, …)?
* Explain training–serving skew and how this code avoids it.
* Why is damped persistence a *strong* baseline, and why does it struggle after 2019?
