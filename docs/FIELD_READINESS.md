# Field readiness: does KadalCast work where it is needed?

The people who need marine-heatwave warnings (fishers, boat owners, fisheries extension officers and reef
monitors in Malpe, Gangolli, Bhatkal, Karwar or Lakshadweep) often have budget Android phones, patchy 2G/3G at
sea or at the harbour, shared devices, and no laptop. KadalCast is built for those conditions and **tested under
them**, not assumed to have a good connection. Every number below was measured by the scripts in `field/`; re-run
them with the commands at the end.

## What was built for low-resource conditions

| Problem in the field | Design response |
|---|---|
| Slow or expensive data | The phone app's first load is **10.6 KB on the wire** (HTML 2.1 KB + JS 4.8 KB + forecast 3.1 KB, gzip). No frameworks, fonts, maps or images on the first screen. |
| Connection drops after the first visit | **Workbox service worker** (Google's standard offline toolkit) precaches the app shell. The forecast is cached with a *network-first, 4-second timeout* strategy and is also kept in `localStorage`. The app opens with **no network at all**. |
| "Lie-fi" (connected, but nothing arrives) | The app paints instantly from the saved copy. The service worker gives up on the network after 4 s and serves the cache. |
| Old or cheap phones, old browsers | ES5 JavaScript (no modern syntax), `XMLHttpRequest` (not `fetch`), system fonts only, about 10 MB of JS heap. |
| No JavaScript (proxy browsers, very old phones) | The forecast table for all Karnataka harbours is **pre-rendered into the HTML** at build time. |
| Language | Kannada and English, switchable, remembered on the device. Kannada uses the phone's own font. |
| Shared phones and forwarding | Every harbour gets an **SMS-length bulletin**: English ≤ 160 GSM-7 characters (one SMS), Kannada ≤ 140 characters (two Unicode SMS), with Share and Copy buttons (WhatsApp/SMS). |
| Users must know how old the data is | Always shows *Satellite data up to …* and *Downloaded …*. A banner warns when offline or when the forecast is > 3 days old. |
| Weak connectivity at the *producing* end (a fisheries office, a college lab) | A rolling **day cache**: after the first run, only the new day is downloaded (~1.6 MB). Failed downloads are retried and never crash the run; short gaps (≤ 3 days) are interpolated; with no network the forecast is issued from the cache; if the cache is too thin, the last forecast is served and marked *stale*. |
| Weak computers | Inference uses ONNX Runtime (no PyTorch, no GPU). One forecast takes 2.6 s on **one CPU core with one thread**, peak 375 MB RAM. |
| Many users | The app is static files served by GitHub Pages' CDN (unlimited readers at zero cost). The REST API is stateless and horizontally scalable. |

## Results: phone app (Playwright + Chromium, emulated low-end Android)
Device: 360×640 screen, 2× pixel density, **CPU slowed 6×** (budget-phone class) for 2G/3G; Android Chrome user agent.
Network shaping via the Chrome DevTools Protocol. The server gzips responses like GitHub Pages.

| Network | First content | Forecast usable (cold) | Bytes on the wire | Requests | Repeat visit | Repeat bytes |
|---|---|---|---|---|---|---|
| **2G / EDGE**: 250 kbps, 800 ms RTT | 1.1 s | **3.0 s** | **10.6 KB** | 3 | 0.44 s | **0** |
| Slow 3G: 400 kbps, 400 ms RTT | 0.7 s | 1.7 s | 10.6 KB | 3 | 0.47 s | 0 |
| 4G: 9 Mbps, 60 ms RTT (CPU 1×) | 0.1 s | 0.3 s | 10.6 KB | 3 | 0.08 s | 0 |

| Check | Result |
|---|---|
| **Fully offline** (server killed, device offline), reload | ✅ App ready in 0.24 s, all 20 harbours available, offline banner + download time shown |
| **Lie-fi** (forecast request held 60 s by the server) | ✅ Usable in 0.33 s from the saved copy |
| **Stale data** (forecast 6 days old) | ✅ Banner: "This forecast is 6 days old." |
| **Kannada** while offline | ✅ Switches and renders (Noto Sans Kannada, as on Android) |
| **JavaScript disabled** | ✅ Pre-rendered table with all 7 Karnataka harbours and weekly chances |
| JS heap after load | ~10 MB |

### The 3D website never reaches a phone that cannot carry it
The site's front page is a React + three.js app (about 0.7 MB). A 1 KB inline script runs before any of it and sends the
visitor to the Lite app at `/lite/` instead. Each case below is a separate browser run in the field test; "heavy
bundles" counts requests for the 3D site's JavaScript.

| Visitor | Lands on | Time | Heavy bundles downloaded |
|---|---|---|---|
| Phone reporting 2 GB of memory | `/lite/` | 90 ms | 0 |
| Data-saver mode on | `/lite/` | 98 ms | 0 |
| Slow 3G connection | `/lite/` | 92 ms | 0 |
| JavaScript disabled | `/lite/` (through `<noscript>`) | – | 0 |
| No WebGL, old browser, or offline | `/lite/` (same script; not run as separate cases) | – | 0 |
| Desktop on 4G | 3D site: text in 0.66 s, 0.72 MB in 17 requests, 0 page errors | | |

The Lite app links to the 3D site ("3D site (large download)"), and the 3D site's header has a "Low-data version"
button; either choice is remembered on the phone.

<p align="center"><img src="field/lite_screens.png" width="100%" alt="KadalCast Lite on an emulated 360px phone: English on 2G, Kannada offline, offline banner, JavaScript disabled"></p>

## Results: forecast pipeline (real NOAA data on AWS)

| Scenario | Result |
|---|---|
| Cold start (empty cache) | 90 days, 137 MB transferred, 8.0 s on a datacentre link; **1.24 MB kept on disk** |
| **Daily update** (normal operation) | **1 file, 1.59 MB**, 0.9 s |
| Daily update on a **2G link** (250 kbps, paced) | 1.59 MB in 52 s |
| **Flaky link**: 25% of connections dropped (cold start) | 34 drops, **90/90 days fetched, 0 failed** (retries with backoff), 14.7 s |
| No network | Forecast issued from the cache in 2.6 s (`connectivity.network_ok = false`) |
| **One core, one thread** (old laptop / single-board computer) | 2.64 s, peak RSS 375 MB |
| Cache missing a 3-day stretch | Interpolated (unit test). A 4-day gap is refused, and the previous forecast is served as *stale* (unit test) |

## Results: REST API (scalability)
2 uvicorn workers on a 4-vCPU machine (the load generator shared the same CPUs), 4,000 mixed requests
(point forecasts, harbour forecasts, bulletins, regions), 64 concurrent clients:
**468 requests/s, 0 errors, median 119 ms, p95 190 ms** (p99 886 ms during warm-up). Forecasts are precomputed once
a day, so serving is a lookup: add workers or containers to scale linearly. The phone app doesn't need the API at all.

## Honest limits of this testing
* Phone results are **emulated** (CPU throttling + network shaping in Chromium). Before field use, check on a
  real entry-level Android phone (e.g. 2–3 GB RAM, Android 8–10) and with real users at a harbour.
* The 2G pipeline figure paces the download by its size; it does not model packet loss at the TCP level.
  Packet loss is covered separately by the dropped-connection test.
* Kannada strings and bulletins were written for clarity, but **must be reviewed by a native speaker** familiar with
  coastal fishing terms (local names used: ಬೂತಾಯಿ oil sardine, ಬಂಗುಡೆ mackerel).
* An SMS gateway is not included (it needs a paid provider and DLT registration in India). The bulletins are ready
  to send, and the Share button covers WhatsApp/SMS forwarding from any phone.

## Re-run the tests
```bash
python -m kadalcast.forecast && python -m kadalcast.site        # build the app from the latest forecast
node field/field_test.cjs site docs/field/web_results.json docs/field   # phone: 2G/3G/4G, offline, lie-fi, no-JS
python field/pipeline_field_test.py                               # pipeline: cold/daily/2G/flaky/1-core
python field/api_load_test.py 4000 64                             # API throughput
pytest -q tests/test_resilience.py                                # caching, gaps, offline fallback, SMS limits
```
CI repeats the phone field test on every push (`.github/workflows/ci.yml`).
