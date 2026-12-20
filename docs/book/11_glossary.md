# Chapter 11: Glossary

| Term | Meaning |
|---|---|
| **Anomaly (SSTA)** | SST minus the climatology for that day and cell |
| **AR(1) / red noise** | a series where today ≈ a × yesterday + noise; the model behind damped persistence |
| **AUC (ROC)** | probability that a random heatwave day gets a higher forecast probability than a random non-heatwave day; 0.5 = chance, 1 = perfect |
| **AWS Open Data** | free public datasets hosted by Amazon (here, NOAA OISST in S3) |
| **Baseline (climate)** | the reference years for climatology: 1983–2012 |
| **Baseline (model)** | a simple forecast to beat: climatology, persistence, damped persistence |
| **Brier score** | mean of (forecast probability − outcome)², where the outcome is 0 or 1; lower is better |
| **Brier skill score (BSS)** | 1 − Brier/Brier_reference; >0 means better than the reference |
| **Calibration / reliability** | forecasts of p% verify about p% of the time |
| **Climatology** | average conditions for a calendar day over the baseline |
| **CRPS** | continuous ranked probability score: error of a whole forecast distribution, in °C; lower is better |
| **CSI** | critical success index = hits / (hits + misses + false alarms) |
| **DMI / IOD** | Indian Ocean Dipole index: west minus east tropical Indian Ocean SST anomaly |
| **Early stopping** | keep the checkpoint with the best validation score |
| **ENSO / Niño-3.4** | El Niño–Southern Oscillation, measured by the central Pacific box average |
| **Ensemble** | several models whose forecasts are combined |
| **GSM-7** | the 7-bit SMS alphabet; one SMS = 160 GSM-7 characters or 70 Unicode characters |
| **Hobday definition** | MHW = SST above the 90th-percentile threshold for ≥ 5 days, gaps ≤ 2 days merged |
| **INCOIS** | Indian National Centre for Ocean Information Services (official ocean advisories) |
| **Isotonic regression** | a monotone (never decreasing) curve fitted to data; used to recalibrate probabilities |
| **Issue date / lead** | the newest data day / how many days ahead a forecast is for |
| **Leakage** | information from the evaluation period sneaking into training |
| **LightGBM** | fast gradient-boosted decision trees |
| **Lie-fi** | a connection that looks alive but delivers nothing |
| **MHW** | marine heatwave |
| **netCDF** | self-describing scientific array file format (HDF5 inside) |
| **NLL** | negative log-likelihood, the loss for probabilistic predictions |
| **OISST** | NOAA Optimum Interpolation SST, daily, 0.25° |
| **ONNX / ONNX Runtime** | portable neural-network format / lightweight engine to run it |
| **Persistence** | forecast that tomorrow's anomaly equals today's |
| **Permutation importance** | how much a score worsens when one input is shuffled |
| **Precache** | files a service worker stores at install time |
| **Progressive enhancement** | the page works as plain HTML, and JavaScript adds features |
| **PWA** | progressive web app: installable, offline-capable website |
| **SEDI** | symmetric extremal dependence index, a rare-event skill score |
| **Service worker** | browser script that can serve requests from a cache (offline) |
| **Skip connection** | U-Net link copying encoder detail to the decoder |
| **Stale** | a forecast built from data more than 3 days old |
| **Threshold anomaly** | threshold − climatology: how far above normal counts as a heatwave |
| **U-Net** | encoder–decoder convolutional network with skip connections |
| **Workbox** | Google's library for generating service workers |
