# KadalCast model card

## What it does
KadalCast forecasts **marine-heatwave (MHW) conditions** in the Arabian Sea (0–28°N, 50–78°E, 0.25° grid,
9,145 ocean cells) for every day **1 to 28 days ahead**. For each cell and lead it outputs:

* the expected sea-surface-temperature (SST) anomaly `μ` and its uncertainty `σ` (Gaussian),
* `P(MHW conditions)` = P(SST > the Hobday 90th-percentile threshold for that calendar day),
* `P(Strong or worse)` = P(SST − climatology > 2 × (threshold − climatology)), following the Hobday et al. (2018) categories.

## Data
| Item | Detail |
|---|---|
| Source | NOAA OISST v2.1 daily, 0.25°, AVHRR-only (Huang et al., 2021), from the AWS Open Data registry |
| Period | 1 Jan 1982 to the latest preliminary day (the build used for this card ends 18 Dec 2026) |
| Volume | 16,423 daily global fields (~25 GB streamed); the domain cut-out is ~220 MB compressed |
| Climate indices | Niño-3.4 and the Indian Ocean Dipole (DMI) computed from the same global fields |
| Climatology | Hobday et al. (2016): fixed 1983–2012 baseline, 11-day window, 31-day smoothing, 90th percentile |

## Model
* **Deployed model:** a 2-member ensemble of probabilistic U-Nets (the forecast probability is the mean of the
  members' probabilities; the anomaly forecast is the mixture mean and spread). Member 1 is trained as below. Member 2 adds
  *climate-shift augmentation*: a random basin-wide offset δ ~ U(−0.4, +1.0) °C is added to all input anomaly
  frames and to the targets of 80% of samples, with the fixed MHW thresholds unchanged.
* **Selection (validation 2015–2018, lead-averaged):** the ensemble beat both single members on RMSE (0.529 vs
  0.533/0.535 °C), Brier skill (0.387 vs 0.383/0.375), CRPS (0.281 vs 0.283/0.284) and AUC (0.803 vs 0.802/0.795).
  Augmentation alone did *not* improve validation skill; its value is as a diverse ensemble member.
* **Architecture (each member):** 3-level U-Net (2.0 M parameters, GroupNorm, GELU, residual conv blocks, dropout 0.1).
* **Inputs (24 channels):** 12 SST-anomaly frames (lags 0, 1, 2, 3, 5, 7, 10, 14, 21, 30, 45, 60 days), the
  90-day mean anomaly (the slowly varying "background warming" state), the MHW-threshold anomaly and the climatology
  for the issue day, day-of-year sin/cos, Niño-3.4 and DMI (daily and 30-day mean), normalised lat/lon, and the land mask.
* **Output head:** `μ = sigmoid(a_L) · SSTA_t + U-Net correction` (residual learning on a learnable per-lead damped
  persistence) and `σ = softplus(·) + 0.02`.
* **Loss:** Gaussian negative log-likelihood + binary cross-entropy on the analytically derived exceedance
  probability `p = 1 − Φ((thr − μ)/σ)`. This trains the event probability directly while keeping a full predictive distribution.
* **Training:** AdamW with one-cycle LR (max 1.5e-3), batch 16, 3,500 random issue dates per epoch, CPU only
  (4 cores, ~4–5 min/epoch). Validation loss is tracked every epoch and the best checkpoint is kept (early
  stopping): member 1 at epoch 4, member 2 at epoch 11 (`docs/figures/training_curves.png`). Both are exported to
  ONNX (parity with PyTorch < 1e-6).

## Evaluation protocol
* **Chronological splits.** Train 1982–2014; validation 2015–2018; **test 2019-03-01 → 2026-11-20**, never used
  for any training or model-selection decision. Training samples whose 28-day targets would reach the validation
  period are dropped, to prevent leakage.
* **Benchmarks:** climatology, persistence, damped persistence (per-cell/lead/month AR(1) regression with Gaussian
  residuals: a strong probabilistic statistical baseline), and LightGBM (per-cell gradient boosting with 26
  engineered features; one regressor and one classifier per lead).
* **Metrics:** RMSE and anomaly correlation (ACC) of SST anomalies; Brier score and Brier skill score (BSS),
  ROC-AUC, CSI, SEDI and reliability of MHW-condition probabilities; Gaussian CRPS. Scores are computed for the whole
  domain and for the Karnataka shelf, Kerala coast and Lakshadweep sub-regions.

See `artifacts/metrics.json`, `artifacts/metrics_summary.csv` and the README for the numbers.

## Post-processing and weakness audit
* **Calibration:** isotonic recalibration of P(MHW conditions) per lead, fitted on the validation years
  (`artifacts/calibration.json`). On test, Brier −0.6% (Arabian Sea) and −3.0% (Karnataka shelf), so it is deployed.
  Alert and Warning probabilities are capped so P(Warning) ≤ P(Alert) ≤ P(MHW).
* **Known weaknesses** (`python -m kadalcast.diagnostics`): lowest skill in the May–August monsoon months, and onsets
  are harder than ongoing events (onset discrimination AUC 0.71 at 7 days; 59% of onsets caught at a 30% bar).
  For early warning, read ~30% as "watch".

## Limitations and responsible use
* **Satellite SST only.** There is no subsurface ocean information (mixed-layer depth, heat content) and no atmospheric
  forecast. Skill comes from persistence, propagation and large-scale climate modes. Beyond ~4 weeks, dynamical models
  (or inputs such as ocean heat content) are needed.
* **Fixed baseline.** With a fixed 1983–2012 baseline, long-term warming itself produces more MHW days (by design, as
  in Hobday et al. 2016). A detrended or moving baseline would answer a different question.
* **"MHW conditions" vs events.** The forecast target is daily exceedance of the 90th-percentile threshold. The
  ≥5-day event rule is applied to observations (and can be applied to forecast sequences), but the headline scores are per day.
* **Preliminary data.** The most recent ~2 weeks of OISST are preliminary and are revised later.
* **Not an official service.** This is a research and educational system. For operational advisories in India,
  refer to INCOIS (Indian National Centre for Ocean Information Services).

## References
Hobday et al. 2016 (*Prog. Oceanogr.* 141); Hobday et al. 2018 (*Oceanography* 31(2)); Huang et al. 2021
(*J. Climate* 34); Koul et al. 2023 (*GRL*); Howard et al. 2026 (*Environmental Data Science*); Ronneberger et al. 2015
(U-Net); Gneiting & Raftery 2007 (proper scoring rules); Ferro & Stephenson 2011 (SEDI).
