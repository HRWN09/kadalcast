# Project research: picking a standout, real-data project

**Goal:** one portfolio project that (a) doesn't overlap with existing work (VetDiagno, solar EL defect
detection, turbofan RUL paper, agentic POS desk, SQLite→Postgres ELT, NutriSaathi, CaseCast, offline
department chatbot), (b) runs on 100% real, authoritative data, (c) uses an AI & DS skill set (ML, data
pipelines, dashboards, cloud, FastAPI/Next.js), and (d) gives a strong interview story.

## How the candidates were scored

| Criterion | Why it matters on a resume |
|---|---|
| Uniqueness | Recruiters see the same Kaggle projects (Titanic, house prices, churn) constantly. A rare topic makes them stop and read. |
| Real and live data | Authoritative public sources (NOAA, ESA, Copernicus), not toy CSVs. "Live" means new data arrives daily, so the system really runs. |
| ML depth | Spatio-temporal deep learning, probabilistic outputs, calibration, honest baselines. |
| Engineering depth | Data at the tens-of-GB scale, reproducible pipeline, API, dashboard, CI, scheduled jobs. |
| Local impact | A problem from home (coastal Karnataka) is a memorable interview story. |
| Fit with background | Builds on the turbofan RUL paper (time series) and the CGI work (pipelines and dashboards), without repeating them. |

## Shortlist

| # | Project | Data sources (all public) | Unique | ML | Eng | Impact | Live | Verdict |
|---|---|---|---|---|---|---|---|---|
| **1** | **KadalCast: marine heatwave early warning for the Arabian Sea and Karnataka coast** | NOAA OISST v2.1 daily satellite SST 1981–today (AWS Open Data); ENSO and IOD indices derived from the same global fields | ★★★★★ | ★★★★★ | ★★★★★ | ★★★★★ | ✅ daily | **Chosen** |
| 2 | Western Ghats rainfall-triggered landslide nowcasting | NASA Global Landslide Catalog; Copernicus DEM GLO-30 (AWS); ESA WorldCover 10 m (AWS); ERA5 rainfall (Google ARCO-ERA5) | ★★★★★ | ★★★★ | ★★★★ | ★★★★★ | ⚠️ | Runner-up |
| 3 | ML post-processing of global AI weather models for Indian monsoon rainfall | WeatherBench2 (Google Cloud): ERA5 plus baseline model forecasts | ★★★★ | ★★★★★ | ★★★★ | ★★★★ | ❌ | Too compute-heavy for a laptop |
| 4 | PM2.5 forecasting for Indian cities | OpenAQ archive (AWS), CPCB stations via OpenAQ, ERA5 meteorology | ★★ | ★★★ | ★★★ | ★★★★ | ✅ | Over-done topic |
| 5 | Land-cover change and lake encroachment around Bengaluru | Sentinel-2 L2A COGs (AWS), ESA WorldCover labels (AWS) | ★★★ | ★★★ | ★★★★ | ★★★★ | ✅ | Labels are themselves model outputs |
| 6 | Bengaluru bus network accessibility and equity analytics | BMTC GTFS (community-published on GitHub), OpenStreetMap | ★★★ | ★★ | ★★★ | ★★★★ | ⚠️ | Less ML depth |

### Why KadalCast won
* **It's a real, unsolved operational problem close to home.** Arabian Sea marine heatwaves are rising and are
  linked to the pelagic fishery (oil sardine, mackerel) that Malpe, Mangaluru and Kochi depend on. They also
  bleach the only coral patch on the Karnataka coast (Netrani Island) and the Lakshadweep atolls. Koul et al.
  (2023, *GRL*) argued that timely Arabian Sea MHW prediction would let the oil-sardine fishery take
  precautions.
* **It's at the research frontier, but feasible.** Howard et al. (accepted Jan 2026, *Environmental Data
  Science*) showed a U-Net can give skilful sub-seasonal MHW forecasts for the North Indian Ocean. KadalCast
  rebuilds that idea end to end, at 0.25° daily resolution, with a Karnataka focus, on a laptop-sized compute budget.
* **The data is 100% real and authoritative.** NOAA's OISST v2.1 is the reference SST product used by
  NOAA's own MHW tracker. It is about 16,400 daily global fields (~25 GB) streamed straight from AWS Open Data.
* **It's live.** OISST updates daily (about a 1-day lag for preliminary fields), so the forecaster runs every
  day in GitHub Actions and publishes a fresh 4-week outlook. Few student projects can say that.
* **There's no overlap** with any existing project, and it shows a different modality: geospatial
  climate data on a grid.

### Runner-up notes (if you want a second project later)
* **Landslides (#2):** very strong story (Wayanad 2024, Shirur/Uttara Kannada 2024, Kodagu 2018), but the
  label data is the weak point. The data.gov export of NASA's catalog is a one-time snapshot current as of
  March 2016 (the live catalog is an ArcGIS service), and it is presence-only with reporting bias. It would need
  careful negative sampling and a spatial cross-validation design. The DEM and land-cover layers above are all
  on AWS Open Data and easy to fetch.
* **Weather post-processing (#3):** excellent ML depth, but training needs GPUs, and the ERA5 copy in
  WeatherBench2 stops at 2023, so there's no live demo.

## Uniqueness check (Dec 2026)
* **Student and open-source projects:** searching the web and GitHub turned up no student or open-source project
  that does probabilistic, multi-week marine-heatwave forecasting for the Arabian Sea, let alone one
  aimed at Karnataka harbours. The closest work is academic: Howard et al. (2026, *Environmental Data Science*),
  which itself notes how little region-specific MHW forecasting exists for the North Indian Ocean.
* **Government services (important context):** INCOIS already publishes *marine-heatwave monitoring* (daily
  advisories and weekly bulletins with Watch / Alert / Warning levels for 14 coastal sectors). It also sends *Potential
  Fishing Zone* advisories in Kannada by SMS to ~8 lakh fishers. KadalCast does **not** duplicate these. It adds what
  they don't publish: an **open, verified, probabilistic forecast up to 4 weeks ahead**, per harbour, in an app that works offline
  on a budget phone. It also uses the same Watch/Alert/Warning language so it complements the official service. It
  tells users to follow INCOIS and Fisheries Department advisories.

## Ideas suggested elsewhere, weighed
| Idea | Data reality (checked) | Overlap / uniqueness | Verdict |
|---|---|---|---|
| Malpe/Udupi **fishing-zone** forecast (Global Fishing Watch, Copernicus Marine, INCOIS) | GFW and Copernicus Marine need accounts/API keys. Most Malpe boats are small and not AIS-tracked, so GFW "fishing effort" labels would be biased toward large vessels. | INCOIS already issues daily PFZ advisories **in Kannada by SMS** to ~8 lakh fishers | ❌ Would duplicate a mature government service with weaker labels. Instead, KadalCast's harbour forecasts and fisher-facing bulletins cover the fishing-community angle. |
| Karnataka **reservoir water-shortage** early warning (CWC levels, rainfall, satellite water area) | CWC storage is published as weekly PDF bulletins / India-WRIS portals (scraping, no bulk API). Satellite water area is feasible (Sentinel-2 on AWS, JRC surface water). | Reservoir-level prediction is a common student topic | ⚠️ Viable second project, but less unique; the label data is fragile. |
| **Crop-burning smoke-aware AQ** forecast (CPCB, NASA FIRMS, weather) | CPCB via OpenAQ (AWS) is fine; FIRMS needs a map key. | Mainly a Punjab–Haryana–Delhi problem, and PM2.5 forecasting is among the most common student projects | ❌ Not local, not unique. |
| **KadalCast** (chosen) | 100% open NOAA data on AWS, daily, 45-year archive | Nothing comparable from students; complements INCOIS | ✅ |

## Data sources surveyed
* NOAA OISST v2.1 on AWS: https://registry.opendata.aws/noaa-cdr-oceanic/ (bucket `noaa-cdr-sea-surface-temp-optimum-interpolation-pds`)
* Google ARCO-ERA5 (analysis-ready ERA5, Zarr): https://cloud.google.com/storage/docs/public-datasets/era5
* WeatherBench2: https://weatherbench2.readthedocs.io/
* Copernicus DEM GLO-30 on AWS: https://registry.opendata.aws/copernicus-dem/
* ESA WorldCover on AWS: https://registry.opendata.aws/esa-worldcover-vito/
* Sentinel-2 L2A COGs on AWS: https://registry.opendata.aws/sentinel-2-l2a-cogs/
* OpenAQ archive on AWS: https://registry.opendata.aws/openaq/
* NASA Global Landslide Catalog: https://catalog.data.gov/dataset/global-landslide-catalog-export and https://gpm.nasa.gov/landslides/data.html
* Indian government portals (data.gov.in, ISRO Bhuvan and MOSDAC, IMD gridded rainfall) are worth knowing.
  Several need registration or don't allow automated bulk download.

## Key references
* Hobday, A. J. et al. (2016). A hierarchical approach to defining marine heatwaves. *Progress in Oceanography*, 141, 227–238.
* Hobday, A. J. et al. (2018). Categorizing and naming marine heatwaves. *Oceanography*, 31(2).
* Huang, B. et al. (2021). Improvements of the Daily Optimum Interpolation Sea Surface Temperature (DOISST) Version 2.1. *Journal of Climate*, 34, 2923–2939.
* Koul, V. et al. (2023). Summer Arabian Sea marine heatwaves predictable seven months ahead. *Geophysical Research Letters*.
* Howard, E., Subramanian, A., Nadimpalli, R., Giglio, D., Hoteit, I. (2026). Skillful subseasonal Indian Ocean marine heatwave forecasts using a neural network. *Environmental Data Science*. https://www.cambridge.org/core/journals/environmental-data-science/article/skillful-subseasonal-indian-ocean-marine-heatwave-forecasts-using-a-neural-network/6DBF5C0FAC53BF861EFF50EB8F741475
* Ronneberger, O. et al. (2015). U-Net: Convolutional networks for biomedical image segmentation. *MICCAI*.
* INCOIS marine heatwave bulletins: https://incois.gov.in/site/mhw_bulletin.jsp
* INCOIS Potential Fishing Zone advisories (multi-language incl. Kannada): https://incois.gov.in/MarineFisheries/TextDataHome?mfid=1 ; PIB release on SMS reach: https://pib.gov.in/PressReleasePage.aspx?PRID=2247541
