# Chapter 3: Defining a heatwave

## 3.1 Climatology: what is "normal" for this day?
**Climatology** is the average SST for each calendar day at each cell, over a fixed **baseline** period. KadalCast
uses **1983–2012** (30 years), the convention in Hobday et al. (2016).

`compute_climatology()` in `src/kadalcast/mhw/climatology.py` does this in three steps:

1. **A 366-day calendar.** `doy366()` numbers days so that 1 March is always day 61. In non-leap years day 60
   (29 Feb) is simply skipped. This keeps every season aligned across years.
2. **An 11-day window.** For day *d*, pool all baseline values from days *d − 5 … d + 5* of every year
   (≈ 30 × 11 = 330 values per cell). The mean of that pool is the climatology. The **90th percentile** is the
   **heatwave threshold**: the value exceeded on only 10% of normal days.
3. **31-day smoothing.** Both curves are smoothed with a 31-day moving average that wraps from December to January, so
   they don't wiggle with sampling noise.

The **anomaly** is `SSTA = SST − climatology(day of year)`. The **threshold anomaly** `thr_anom = threshold −
climatology` (typically 0.4–1 °C) is how much warmer than normal you must be to count as "heatwave conditions".

## 3.2 The Hobday event rules
`src/kadalcast/mhw/detect.py`:

1. **Exceedance:** each day, is SST > threshold? (a yes/no series per cell)
2. **Minimum duration:** keep only runs of **≥ 5 consecutive** exceedance days (`event_runs()`).
3. **Gap merging:** two events separated by **≤ 2 days** become one event.

Order matters: short runs are dropped *before* merging, so two 3-day blips with a 1-day gap are *not* an event. That
exact case is a unit test (`tests/test_mhw.py`).

## 3.3 Categories (Hobday et al., 2018)
With `r = (SST − clim) / (threshold − clim)`: Moderate 1 ≤ r < 2, Strong 2 ≤ r < 3, Severe 3 ≤ r < 4, Extreme r ≥ 4.
(`category()`). An anomaly twice as far above normal as the threshold is "Strong".

## 3.4 INCOIS-style levels
INCOIS bulletins use **Watch / Alert / Warning** for SST above the 90th-percentile threshold by 0–0.5 °C, 0.5–1 °C
and > 1 °C (`LEVELS` in `config.py`). KadalCast reports these too, so users see the same words as the official service.

## 3.5 Event statistics
For a region (for example the Karnataka shelf average), `detect_events()` returns a table with start, end, peak date,
duration, maximum and mean intensity (°C above climatology), **cumulative intensity** (sum of daily anomalies,
°C·days) and category. The catalogues are in `artifacts/events/*.csv`.

## 3.6 Why a *fixed* baseline?
Because the baseline is fixed at 1983–2012, a warming ocean produces more and more heatwave days. That is
intentional: marine life feels *absolute* heat. The alternative (a moving or detrended baseline) answers a different
question: "unusual compared with recent years". Being able to explain this choice is a classic viva question.

## 3.7 What the 45 years show
From `python -m kadalcast.analysis` (`artifacts/analysis_summary.json`):

| | 1982–1991 | 2017–2026 | Trend |
|---|---|---|---|
| Karnataka shelf, MHW days/yr | 12.6 | **133.1** | +34 days/yr per decade |
| Whole Arabian Sea, MHW days/yr | 13.1 | **108.5** | +28 days/yr per decade |
| Karnataka shelf events | 43 in 1982–2003 | 100 in 2004–2026 | |

The calendar figure (`docs/figures/karnataka_mhw_calendar.png`) shows each heatwave day since 1982 coloured by
category. Early decades are nearly empty; 2023–2026 are mostly filled.

![MHW days per year](../figures/mhw_days_per_year.png)

![Karnataka calendar](../figures/karnataka_mhw_calendar.png)

## 3.8 Checkpoint
* Compute the heatwave threshold by hand for one cell: which values go into the pool for 15 June?
* Why drop short runs before merging gaps?
* Why does the number of heatwave days increase even though the definition is "unusual"?
