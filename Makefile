PY ?= python
.PHONY: setup setup-train data cube analysis train gbm export evaluate figures diagnostics forecast site field book api dashboard test all

setup:            ## runtime only: forecast, API, dashboard (no PyTorch)
	$(PY) -m pip install -e ".[dashboard,dev]"
setup-train:      ## full training stack
	$(PY) -m pip install -e ".[train,dashboard,dev]"

data:             ## stream ~16,400 daily NOAA OISST files from AWS (~25 GB transferred, ~220 MB kept), ~7 min
	$(PY) -m kadalcast.data.oisst --start 1982 --workers 24
cube:             ## analysis cube + Hobday climatology/threshold + MHW detection, ~4 min
	$(PY) -m kadalcast.data.build
analysis:         ## 45-year MHW climate analysis + figures + event catalogues
	$(PY) -m kadalcast.analysis
train:            ## two U-Net ensemble members (CPU ~2 h each); best epoch kept by validation loss
	$(PY) -m kadalcast.train --epochs 40 --samples-per-epoch 3500 --tag unet_noaug --seed 42
	$(PY) -m kadalcast.train --epochs 24 --samples-per-epoch 3500 --tag unet_aug --seed 7 --shift-aug -0.4 1.0 --pct-start 0.2
gbm:              ## LightGBM benchmark
	$(PY) -m kadalcast.models.gbm
export:           ## PyTorch -> ONNX ensemble members (+ parity check)
	$(PY) -m kadalcast.inference --ckpt artifacts/unet_noaug.pt artifacts/unet_aug.pt
evaluate:         ## test-period verification of all models
	$(PY) -m kadalcast.evaluate
figures:          ## skill figures from metrics
	$(PY) -m kadalcast.report
diagnostics:      ## weakness audit + isotonic recalibration (fit on validation, scored on test)
	$(PY) -m kadalcast.diagnostics
forecast:         ## live 4-week outlook from the newest satellite data
	$(PY) -m kadalcast.forecast
site: forecast
	$(PY) -m kadalcast.site
field:            ## field tests: emulated budget phone on 2G/3G/offline, flaky links, API load
	node field/field_test.cjs site docs/field/web_results.json docs/field
	$(PY) field/pipeline_field_test.py
	$(PY) field/api_load_test.py 4000 64
book:             ## render docs/book/*.md to docs/KadalCast_Book.pdf
	$(PY) field/build_book.py
api:
	uvicorn kadalcast.api.app:app --reload
dashboard:
	streamlit run dashboard/app.py
test:
	pytest -q

all: data cube analysis train gbm export evaluate figures diagnostics forecast site
