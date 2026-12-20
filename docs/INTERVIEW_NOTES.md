# Interview prep: KadalCast

Short answers to the questions interviewers usually ask about a project like this. Know them cold.

## The 30-second pitch
"Marine heatwaves are long spells of unusually warm sea water. They hit fisheries like the oil sardine
and mackerel catch landed at Malpe and Mangaluru, and they bleach corals at Netrani Island and Lakshadweep.
I built KadalCast, an early-warning system for the Arabian Sea. It streams 45 years of NOAA satellite
sea-surface temperature from AWS (16,000+ daily global fields), detects every heatwave since 1982 using the
standard Hobday definition, and trains a probabilistic U-Net that forecasts the probability of heatwave
conditions for every 25 km cell up to 4 weeks ahead. On a held-out 2019–2026 test period it beats persistence,
a damped-persistence statistical model and a LightGBM benchmark. It runs every day in GitHub Actions and publishes a live
outlook, with a FastAPI service and a Streamlit dashboard on top."

## Data and pipeline
* **Why OISST?** It's NOAA's reference daily SST analysis (satellite plus buoys and ships, optimally interpolated),
  0.25°, gap-free since Sept 1981. It's the product NOAA's own MHW tracker uses, and it's openly hosted on AWS.
* **How did you handle 25 GB on a laptop-class machine?** I never stored the global files. Each daily netCDF is
  streamed into memory, the Arabian Sea window is cut out, the climate-index boxes are averaged from the global field, and
  the bytes are dropped. That's 45 parallel yearly shards, about 7 minutes, and 220 MB kept.
* **A bug you hit?** netCDF4/HDF5 is not thread-safe. The parallel downloader used processes and worked, but the live
  forecaster used threads and segfaulted. The fix was to keep downloads parallel and serialise only the parse step with a lock.

## Marine-heatwave definition
* Hobday et al. (2016): SST above the seasonally varying 90th percentile for ≥5 consecutive days; gaps ≤2 days
  are merged. The climatology and threshold use an 11-day window pooled over a fixed 30-year baseline (1983–2012),
  then 31-day smoothing. Categories (Hobday 2018): Moderate/Strong/Severe/Extreme at 1×/2×/3×/4× (threshold − climatology).
* **Why a fixed baseline?** That's the standard for impacts: organisms experience absolute temperature. The trade-off is that
  warming alone increases MHW days. A moving baseline answers "unusual relative to recent years" instead.
* **The finding:** the Karnataka shelf went from ~13 MHW days/yr (1982–91) to ~133 days/yr (2017–26).

## Modelling decisions
* **Why a U-Net?** The target is a spatial field. Convolutions share weights across the grid and capture
  propagation and spatial coherence of anomalies. The skip connections keep 0.25° coastal detail. It's also the
  architecture used by recent Indian Ocean MHW forecasting work (Howard et al., 2026).
* **Residual on damped persistence.** `μ = damp_L · SSTA_t + correction`. The network starts as a sensible
  statistical forecast and only has to learn the departures, which gives faster, more stable training. The damping per lead is learnable.
* **Why predict a distribution?** A heatwave is a threshold exceedance. With a Gaussian `(μ, σ)` the probability
  `1 − Φ((thr − μ)/σ)` is analytic and differentiable, so I add a BCE term on that probability to the NLL. One model gives
  anomaly forecasts, uncertainty and calibrated event probabilities.
* **The 90-day background channel.** The test period is much warmer than training (climate change is a distribution
  shift). Giving the model the recent mean anomaly lets it damp toward the current background rather than toward zero.
  This is also why plain damped persistence does badly in the test period, and why the comparison is instructive.

## Evaluation (what makes it credible)
* **Strict chronological split** (train ≤2014, val 2015–18, test 2019–26). Training issues whose 28-day targets
  reach into validation are dropped, to prevent leakage. The test set is never used for any decision.
* **Strong baselines,** not straw men: persistence is famously hard to beat at short leads for SST. Damped persistence is a
  proper probabilistic AR(1) model, and LightGBM is a strong tabular learner with engineered spatial features.
* **Proper scoring rules:** Brier score / BSS and CRPS reward calibration and sharpness, and reliability diagrams show
  calibration directly. ROC-AUC and SEDI handle the rare-event aspect. ACC is the standard in weather and climate verification.
* **Streaming metrics:** about 2,800 test dates × 28 leads × 9,145 cells is roughly 700 M forecasts per model, so the scores are accumulated incrementally.

## Engineering
* **ONNX export** removes PyTorch from serving. The daily GitHub Action installs only numpy/netCDF4/onnxruntime and
  finishes a forecast in seconds. There's a parity check against PyTorch (< 1e-5).
* **FastAPI** endpoints: point forecast, region summary, gridded fields, maps, event history, metrics, refresh.
* **Tests:** Hobday logic on synthetic series with an injected heatwave, CRPS against numerical integration, metric
  sanity (perfect and random forecasts), feature/target alignment, and an offline end-to-end forecast → API → site test.
* **CI:** ruff + pytest on every push. **CD:** daily forecast → GitHub Pages, plus an archived forecast JSON per day,
  which builds a real-time track record anyone can verify.

## Offline-first and low-resource design
* **Who uses it?** Fishers and extension officers with budget Android phones and patchy 2G/3G. So the first screen is
  10.6 KB (gzip), there are no frameworks, ES5 JavaScript, and system fonts only.
* **How does it work offline?** A Workbox service worker precaches the app shell. The forecast uses *network-first with
  a 4-second timeout*, falling back to the cache, and a `localStorage` copy is the second safety net. A server-rendered table
  covers browsers without JavaScript.
* **How do you know it works?** It's measured, not assumed: Playwright drives Chromium with CPU throttling (6×) and
  2G/3G network shaping via the DevTools protocol. Tests kill the server to check offline mode, hold the data request
  for 60 s ("lie-fi"), and disable JavaScript. The test also caught a real bug: offline users weren't told the data was
  saved, so I now show the download time and an offline banner.
* **Pipeline at the producing end:** a rolling day cache means only ~1.6 MB/day after setup. Retries with backoff, gap
  interpolation (≤3 days), offline forecasting from the cache, and a "stale" fallback mean a bad connection never crashes it.
* **Why SMS-length bulletins?** Phones are shared and messages get forwarded. English fits one GSM-7 SMS (no degree sign,
  which would force UCS-2 at 70 chars), and Kannada fits two Unicode segments.
* **Relation to INCOIS:** INCOIS publishes monitoring bulletins and fishing-zone advisories. KadalCast adds verified
  4-week probabilistic forecasts, uses the same Watch/Alert/Warning language, and points users to official advisories.

## Limitations (say these before they ask)
* Surface-only predictors: no ocean heat content or mixed-layer depth, and no atmospheric forecasts. That's why skill decays by week 4.
* Daily exceedance is the target; event-level (≥5-day) skill is weaker than per-day skill.
* The test period is non-stationary (warming). The model generalises, but a moving-baseline variant would be a good extension.

## Natural extensions (good "what would you do next" answers)
1. Add ERA5 winds and heat fluxes (Google ARCO-ERA5) or ocean heat content to extend skill past 4 weeks.
2. Deep ensembles or MC-dropout for better-calibrated uncertainty; conformal calibration per region.
3. Link to fishery outcomes: correlate forecast MHWs with CMFRI landings for oil sardine and mackerel.
4. A coral-bleaching product: degree heating weeks forecasts for Netrani Island and Lakshadweep.
5. Bias-correct against INCOIS in-situ data; compare with the INCOIS marine heatwave advisory.
