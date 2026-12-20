# Chapter 10: Viva and interview questions

Short model answers. Say them in your own words, and point to the code or figure.

## The problem and the data
1. **What is a marine heatwave?** A spell of ≥ 5 days when SST exceeds the 90th percentile of the 1983–2012 values for
   that calendar day and place (Hobday 2016). Gaps of ≤ 2 days are merged.
2. **Why does it matter for Karnataka?** Pelagic fish (oil sardine, mackerel) move away and corals bleach. Heatwave days
   on the shelf went from ~13/yr to ~133/yr.
3. **What does INCOIS already do, and how is this different?** INCOIS does monitoring bulletins and Kannada PFZ SMS.
   KadalCast adds verified probabilistic forecasts 1–4 weeks ahead per harbour, offline-capable, in the same
   Watch/Alert/Warning language. It complements INCOIS and does not replace it.
4. **Why OISST?** It is NOAA's reference daily SST: gap-free, 0.25°, 1981 onwards, public, and on AWS.
5. **How did you handle 25 GB?** Stream each daily file into memory, cut the domain and compute the indices, then discard
   the file. 220 MB is kept, and the download takes about 7 minutes with parallel processes.
6. **Hardest bug?** HDF5 isn't thread-safe: the forecaster crashed with threads. Downloads stay parallel and parsing sits
   behind a lock.
7. **Why compute ENSO/IOD yourself?** They come from the same global fields, so there is no extra dataset. I validated
   them against known El Niño/La Niña peaks.

## Modelling
8. **Why a U-Net?** The target is a map. Convolutions share weights across space, the encoder captures basin-scale
   drivers, and the skip connections keep coastal detail.
9. **Why predict μ and σ?** A heatwave is a threshold crossing, so P = 1 − Φ((thr − μ)/σ) gives calibrated event
   probabilities and the Alert/Warning levels from one model.
10. **Why NLL + BCE?** NLL makes μ and σ honest. BCE directly trains the event probability users see.
11. **What is "residual on damped persistence"?** μ = learnable damping × today's anomaly + a learned correction. The
    untrained model is already a sensible forecast (a unit test checks this).
12. **Why the 90-day background channel?** It tells the model about the slow warming state, which matters under climate shift.
13. **What went wrong in training and what did you do?** Validation loss bottomed at epoch 4 (overfitting to the cooler
    training era). I kept the best checkpoint, tried climate-shift augmentation, and selected a 2-member ensemble on
    validation. Augmentation alone didn't help; the ensemble did.
14. **How do you avoid leakage?** Chronological splits, dropping training issues whose targets reach validation, test
    used once, and calibration fitted on validation only.
15. **Why LightGBM as a benchmark?** It is a strong, fast tabular learner with spatial features. It wins at day 1 but loses at longer leads
    because it can't see whole-map patterns.

## Evaluation
16. **Brier skill score?** 1 − Brier/Brier_climatology. The day-14 score is 0.44 for KadalCast vs 0.30 LightGBM and 0.23 damped
    persistence.
17. **Why is persistence hard to beat?** SST changes slowly, so at 1–3 days "same as today" is excellent.
18. **What is calibration and is the model calibrated?** p% forecasts should verify p% of the time. The reliability
    diagrams lie close to the diagonal, and the recalibration check is in Chapter 6.
19. **AUC vs Brier?** AUC measures *ranking* (discrimination) and ignores calibration. Brier measures both. Report both.
20. **CRPS?** The error of the whole predicted distribution, in °C. It reduces to absolute error for a point forecast.
21. **Why streaming metrics?** There are ~700 M forecast values per model, so sums are accumulated, not stored.
22. **Where is it weak?** See the audit: by season, by year, onset detection, and the skill map (Chapter 6).
23. **Per-day skill vs events?** The target is daily exceedance. Onsets are harder, so they are measured separately.

## Engineering and deployment
24. **Why ONNX?** It drops the 800 MB PyTorch dependency and runs on any CPU, with parity checked to < 1e-6.
25. **How does the daily job work?** GitHub Actions restores the day cache, downloads ~1.6 MB, forecasts, builds the site
    with Workbox, archives the forecast and deploys to Pages.
26. **What if NOAA or the internet is down?** The sync records errors, the forecast comes from the cache (gaps ≤ 3 days
    interpolated), and otherwise the last forecast is served and marked stale.
27. **How does it scale?** Static files on a CDN for readers, a stateless API (468 req/s on 2 workers), and ~3 s of CPU
    per forecast.
28. **Tests?** 25 pytest tests (algorithm, metrics, alignment, end-to-end API/site, dashboard, resilience) plus field tests in CI.

## Offline-first
29. **How does the app work offline?** A Workbox service worker precaches the shell; data is network-first with a 4 s
    timeout, then cache; there is a localStorage copy; and a server-rendered table covers no-JS browsers.
30. **Why ES5 and XHR?** Old WebViews and cheap browsers. Nothing modern is required.
31. **How much data does it use?** 10.6 KB on first load, 0 bytes on repeat visits.
32. **How did you test low-end conditions?** Playwright + Chromium with CPU throttled 6× and 2G/3G shaping, a killed
    server, lie-fi, stale data, and no-JS. The test found a real bug (missing offline notice), now fixed.
33. **Why SMS-length bulletins?** Phones are shared and messages get forwarded. GSM-7 keeps English to one SMS.

## Judgement
34. **Biggest limitation?** Surface-only inputs (no ocean heat content, no atmospheric forecast), so skill fades by
    week 4. Phone tests are emulated.
35. **What would you do next?** Add ocean heat content and ERA5 winds; test with fishers at Malpe; link to CMFRI catch
    data; a coral degree-heating-weeks product; a Kannada review by native speakers.
36. **Is it an official warning?** No. It is research and decision support, and points to INCOIS.
37. **Why a fixed baseline?** Impacts depend on absolute heat. A moving baseline answers "unusual vs recent years".
38. **Could it run in another region?** Yes: new domain and regions, then re-run the pipeline and retrain.
39. **How do you know the test result isn't luck?** 2,822 daily forecasts × 9,145 cells over 8 years, consistent across
    years (see Chapter 6), and clearly above strong baselines.
40. **What did you personally learn?** Handling climate shift, honest evaluation, and designing for real users' constraints.
