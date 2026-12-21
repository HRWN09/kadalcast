# Run KadalCast on your laptop

Everything needed to run the project is already in the repository: trained models, climatology, the latest forecast, metrics,
figures and the book. No GPU and no big download are needed to run it. Training from scratch is optional.

## 1. Get the code (pick one)
* **From GitHub** (once the repository exists):
  `git clone https://github.com/<your-username>/kadalcast.git` and `cd kadalcast`
* **From the zip** sent in the chat (`kadalcast-source.zip`): unzip it, then open a terminal in the `kadalcast` folder.

## 2. One-time setup

### Windows (PowerShell)
Install **Python 3.12** from python.org (tick "Add python.exe to PATH"). For the offline service worker, also install
**Node.js 22 LTS** (optional: without it a built-in fallback service worker is used).
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -e ".[dashboard,dev]"
npm ci                                # optional: Workbox for the offline web app
cd showcase; npm ci; npm run build; cd ..   # optional: the 3D website (without it, / opens the Lite app)
pytest -q                             # 26 tests, offline, ~2 min
```

### macOS / Linux
```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dashboard,dev]"
npm ci          # optional
(cd showcase && npm ci && npm run build)   # optional: the 3D website
pytest -q
```

## 3. Daily use
| What | Command | Then |
|---|---|---|
| Fresh 4-week forecast from the newest NOAA data | `python -m kadalcast.forecast` | first run downloads ~137 MB once; later runs ~1.6 MB/day |
| Forecast with no internet | `python -m kadalcast.forecast --offline` | uses the local day cache |
| Build the website, phone app + detailed page | `python -m kadalcast.site` | writes `site/` (run the showcase build first for the 3D site) |
| Open the website | `python field/serve.py site 8080` | http://127.0.0.1:8080 (3D site); http://127.0.0.1:8080/lite/ (phone app) |
| Work on the 3D website with live reload | `cd showcase` then `npm run dev` | http://localhost:5173 (keep `serve.py` on 8080 running for its data) |
| Try it on your phone (same Wi-Fi) | `python field/serve.py site 8080 0.0.0.0` | on the phone open `http://<laptop-IP>:8080` (find the IP with `ipconfig`) |
| Dashboard | `streamlit run dashboard/app.py` | http://localhost:8501 |
| REST API | `uvicorn kadalcast.api.app:app --reload` | http://127.0.0.1:8000/docs |
| Read the book | open `docs/KadalCast_Book.pdf` | or `docs/book/*.md` |

Tip for the viva demo: open the phone app on your phone once while on Wi-Fi, then turn on **airplane mode** and reload.
It still works, and shows the offline banner.

## 4. Optional: the full research pipeline
Needs `pip install -e ".[train,dashboard,dev]"` (adds PyTorch and LightGBM, ~1 GB) and about 6–8 hours on a 4-core CPU.
On Windows, run the module commands directly (there is no `make`):
```powershell
python -m kadalcast.data.oisst --start 1982 --workers 16    # ~10 min, 220 MB kept
python -m kadalcast.data.build                              # ~4 min
python -m kadalcast.analysis
python -m kadalcast.train --epochs 40 --samples-per-epoch 3500 --tag unet_noaug --seed 42
python -m kadalcast.train --epochs 24 --samples-per-epoch 3500 --tag unet_aug --seed 7 --shift-aug -0.4 1.0 --pct-start 0.2
python -m kadalcast.models.gbm
python -m kadalcast.inference --ckpt artifacts/unet_noaug.pt artifacts/unet_aug.pt
python -m kadalcast.evaluate --variant unet=artifacts/kadalcast_unet_m0.onnx,artifacts/kadalcast_unet_m1.onnx
python -m kadalcast.report
python -m kadalcast.diagnostics
```
Training can be stopped and continued with `--resume`. On macOS/Linux, `make all` runs the same steps.

## 5. Turn on the live website (after pushing to GitHub)
GitHub repo → **Settings → Pages → Source: GitHub Actions**, then **Actions → Daily forecast → Run workflow**. From then
on it updates every day at 10:17 IST, for free.

## Notes
* All text files are read and written as UTF-8 (Kannada works on Windows). A test enforces this, and CI runs the
  test suite on Windows too.
* `field/measure.py` and the single-core test in `field/pipeline_field_test.py` use Linux-only tools. The rest of the
  project is cross-platform.
