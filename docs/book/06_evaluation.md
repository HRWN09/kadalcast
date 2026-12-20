# Chapter 6: Is it any good?

## 6.1 The rules of a fair test
* **Unseen years only:** 1 Mar 2019 to 20 Nov 2026, **2,822 daily forecasts**, each covering 28 leads × 9,145 cells
  (≈ 720 million forecast values per model).
* **Strong opponents:** climatology, persistence, damped persistence and LightGBM (Chapter 4).
* **Decisions made beforehand:** the ensemble and the calibration were both chosen on the 2015–2018 validation years. The
  test years were scored afterwards.
* **Streaming:** `metrics.py → LeadAccumulator` keeps running sums (for errors, correlations, Brier score, reliability
  bins and ROC histograms) instead of storing every forecast.

## 6.2 The metrics, explained
| Metric | Question it answers | Formula / idea | Good is |
|---|---|---|---|
| **RMSE** | how big are anomaly errors, in °C? | √mean((forecast − observed)²) | low |
| **ACC** (anomaly correlation) | do forecast and observed anomalies go up and down together at each cell? | Pearson correlation over time, averaged over cells | high, 1 = perfect |
| **Brier score** | how good are the heatwave probabilities? | mean((p − o)²), o ∈ {0, 1} | low |
| **Brier skill score (BSS)** | better than the reference? | 1 − Brier / Brier_climatology | > 0, 1 = perfect |
| **ROC-AUC** | does it rank heatwave days above non-heatwave days? | area under hit-rate vs false-alarm curve | 0.5 = chance, 1 = perfect |
| **Reliability diagram** | when it says 70%, does it happen 70% of the time? | bin forecasts, plot observed frequency | on the diagonal |
| **CRPS** | how good is the whole predicted distribution? | closed form for a Gaussian | low (°C) |
| **CSI, SEDI** | rare-event yes/no skill at the best probability cut-off | from the contingency table | high |

Two subtleties worth knowing:
* **AUC ignores calibration.** A model that always says 90% when it means 60% can still have a high AUC. That's why the Brier score and reliability diagrams are reported too.
* **The climatology reference is the *training-era* frequency.** In a warming test period, climatology under-forecasts
  badly, so the BSS partly rewards "knowing it is warmer now". Damped persistence and persistence are the stricter
  comparisons.

## 6.3 Headline results (test years)
| Arabian Sea | RMSE d7 | RMSE d14 | RMSE d28 | BSS d7 | BSS d14 | BSS d28 | AUC d14 |
|---|---|---|---|---|---|---|---|
| **KadalCast ensemble** | **0.46** | **0.53** | **0.59** | **0.52** | **0.44** | **0.38** | **0.81** |
| LightGBM | 0.49 | 0.59 | 0.65 | 0.44 | 0.30 | 0.24 | 0.78 |
| Damped persistence | 0.57 | 0.68 | 0.76 | 0.35 | 0.23 | 0.15 | 0.78 |
| Persistence | 0.50 | 0.62 | 0.73 | 0.29 | 0.10 | −0.05 | 0.71 |

On the Karnataka shelf the day-14 BSS is **0.49** and the AUC 0.81. At day 1 LightGBM is marginally better (BSS 0.83 vs
0.81); from day 3 onwards KadalCast leads on every metric. RMSE is 14% lower than persistence at day 14 and 19% lower at day 28.

![Skill vs lead](../figures/skill_vs_lead.png)

## 6.4 The weakness audit (`python -m kadalcast.diagnostics`)
"Good on average" can hide failure. Five checks look for it.

### (a) Calibration and recalibration
The raw ensemble slightly *under-forecasts* in the warm test years (its reliability curve sits just above the diagonal).
An **isotonic recalibration** curve per lead (a monotone mapping from raw to calibrated probability) was fitted on the
**validation** years only, then scored once on the test years: the Brier score improved by **0.6%** basin-wide and
**3.0%** on the Karnataka shelf, with AUC unchanged. It is deployed in the live forecast
(`artifacts/calibration.json`). Alert/Warning probabilities are capped so P(Warning) ≤ P(Alert) ≤ P(heatwave).

![Calibration](../figures/diag_calibration.png)

### (b) Year by year: does skill decay as the ocean warms?
No. Day-14 BSS is positive in **every** year from 2019 to 2026 (0.17–0.59) and always above damped persistence.
Persistence is *negative* in 5 of the 8 years. Skill is highest in strong-heatwave years (2023, 2024, 2026), when warm
regimes are persistent and large. It is lowest in 2021–22 (La Niña years with more transitions).

![By year](../figures/diag_skill_by_year.png)

### (c) Season: the monsoon is the hard part
Day-14 BSS is lowest from **May to August** (0.31–0.42): monsoon onset, strong winds, upwelling and mixing reshape
the surface quickly. It is highest from November to January (0.45–0.62). Persistence goes negative in May, June and
August. This is where future inputs (winds, ocean heat content) would help most.

![By month](../figures/diag_skill_by_month.png)

### (d) Onsets: can it see a heatwave *starting*?
This is the most demanding test, and the clearest weakness. An onset is the first day of a ≥ 5-day spell with at least
half of the Karnataka shelf above the threshold. There were **39 onsets** in the test years.
* **Discrimination:** for the forecast issued 7 days earlier, KadalCast's shelf-mean probability separates onset days
  from quiet days with **AUC 0.71** (persistence 0.63, damped persistence 0.69). At 14 days it is 0.66 (persistence 0.59).
* **Warning bar matters:** at P ≥ 0.5 it catches only 13% of onsets (it is cautious). At **P ≥ 0.3** it catches **59%**
  of onsets 7 days ahead with a false-alarm ratio of 0.28, and 51% at 14 days. Persistence at its best catches 41–44%.
* **Lesson:** the model is much better at the ongoing warm *regime* than the exact *start day*. For early warning, a
  ~30% chance should already be read as "watch". The app's "Medium" band starts at 30% for this reason.

![Onsets](../figures/diag_onsets.png)

### (e) Where and why
* **Map:** day-14 BSS is positive in **100% of ocean cells** (worst 10% still > 0.32, median 0.44).
* **Permutation importance** (shuffle one input group, measure how much the Brier score worsens): the SST-anomaly
  history dominates (+63% at day 7, +32% at day 14, +15% at day 28). The ENSO/IOD indices grow in importance with lead
  (+1.4% → +4.6%), as physics would suggest: remote drivers matter more for longer forecasts. The 90-day background
  channel adds little *given* the 45- and 60-day history frames, which already carry that information.

![Skill map](../figures/diag_bss_map.png)
![Importance](../figures/diag_importance.png)

## 6.5 How to talk about these results
* Lead with the honest comparison: "Beats damped persistence and LightGBM at every lead from 3 days, in every
  test year, in every ocean cell."
* Then name the weakness yourself: "Onsets are harder than ongoing heatwaves, and the monsoon months are the hardest
  season. I measured both, and here is what would improve them."

## 6.6 Checkpoint
* Why report both AUC and Brier?
* Why fit the calibration on validation and not on test?
* What does an AUC of 0.71 for onsets mean in plain words?
