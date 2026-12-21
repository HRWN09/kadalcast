"""Offline end-to-end test: synthetic 90-day window -> ONNX model -> forecast files -> REST API -> static site."""
import importlib
import json

import numpy as np
import pandas as pd
import pytest

from kadalcast.config import ARTIFACTS_DIR, INDEX_BOXES, SITE_INFO

pytestmark = pytest.mark.skipif(not list(ARTIFACTS_DIR.glob("kadalcast_unet*.onnx")),
                                reason="trained model artifact not present")


@pytest.fixture(scope="module")
def forecast_dir(tmp_path_factory):
    from kadalcast.data.build import load_climatology
    from kadalcast.forecast import run
    from kadalcast.mhw.climatology import doy366

    out = tmp_path_factory.mktemp("fc")
    clim = load_climatology()
    dates = pd.date_range("2026-08-01", periods=90, freq="D")
    d = doy366(dates) - 1
    rng = np.random.default_rng(0)
    warm = np.linspace(0.2, 1.5, 90)[:, None, None]  # steadily warming anomaly -> heatwave building
    sst = clim["clim"][d] + warm + rng.normal(0, 0.1, (90,) + clim["land"].shape)
    sst[:, clim["land"]] = np.nan
    raw_idx = {k: np.full(90, 28.0) for k in INDEX_BOXES}
    meta = run(out, sst_window=(dates, sst.astype(np.float32), raw_idx), make_plots=True)
    assert meta["issued"] == "2026-10-29"
    return out


def test_forecast_outputs(forecast_dir):
    meta = json.loads((forecast_dir / "latest.json").read_text(encoding="utf-8"))
    assert len(meta["target_dates"]) == 28 and set(meta["sites"]) == set(SITE_INFO)
    k = meta["regions"]["karnataka_coast"]
    assert all(0 <= p <= 1 for p in k["mean_prob_mhw"])
    # a strong, building warm anomaly should translate into a high near-term MHW probability
    assert k["mean_prob_mhw"][0] > 0.7
    assert (forecast_dir / "outlook.png").exists() and (forecast_dir / "now.png").exists()


def test_api_endpoints(forecast_dir, monkeypatch):
    monkeypatch.setenv("KADALCAST_FORECAST_DIR", str(forecast_dir))
    from fastapi.testclient import TestClient

    import kadalcast.api.app as appmod

    importlib.reload(appmod)
    c = TestClient(appmod.app)
    assert c.get("/health").json()["forecast_available"] is True
    r = c.get("/forecast/point", params={"lat": 13.3, "lon": 74.6}).json()
    assert len(r["prob_mhw"]) == 28 and 72 < r["grid_lon"] < 75
    assert c.get("/forecast/region/karnataka_coast").status_code == 200
    assert c.get("/forecast/region/atlantis").status_code == 404
    g = c.get("/forecast/grid", params={"lead": 7, "stride": 4}).json()
    assert len(g["values"]) == 28
    assert c.get("/forecast/point", params={"lat": 40, "lon": 74}).status_code == 422


def test_static_site(forecast_dir, tmp_path):
    from kadalcast.site import build

    out = tmp_path / "site"
    build(forecast_dir, out)
    root = (out / "index.html").read_text(encoding="utf-8")
    assert "lite/" in root  # showcase gate (or the no-Node fallback) always offers the Lite route
    lite = (out / "lite" / "index.html").read_text(encoding="utf-8")
    assert "__PRERENDER__" not in lite and "Malpe" in lite and "<table class=\"pre\">" in lite  # works without JS
    details = (out / "details.html").read_text(encoding="utf-8")
    assert "__META__" not in details and "karnataka_coast" in details
    data = json.loads((out / "lite" / "data.json").read_text(encoding="utf-8"))
    assert len(data["sites"]) == len(SITE_INFO) and len(data["sites"][0]["p"]) == 28
    # performance budget for 2G phones: Lite first load (HTML + JS + data) under 60 KB before compression
    first_load = sum((out / "lite" / f).stat().st_size for f in ("index.html", "app.js", "data.json"))
    assert first_load < 60_000, first_load
    assert (out / "sw.js").exists() and (out / "lite" / "manifest.webmanifest").exists()
    # showcase data: JSON + texture atlases (29 tiles of 112 x 112 in a 6 x 5 grid)
    from PIL import Image

    fc = json.loads((out / "data" / "forecast.json").read_text(encoding="utf-8"))
    assert len(fc["sites"]) == len(SITE_INFO) and len(fc["targets"]) == 28
    assert Image.open(out / "data" / "prob.png").size == (672, 560)
    assert Image.open(out / "data" / "mask.png").size == (112, 112)
    for f in ("history.json", "skill.json"):
        assert json.loads((out / "data" / f).read_text(encoding="utf-8")) is not None


def test_api_site_and_bulletin(forecast_dir, monkeypatch):
    monkeypatch.setenv("KADALCAST_FORECAST_DIR", str(forecast_dir))
    from fastapi.testclient import TestClient

    import kadalcast.api.app as appmod

    importlib.reload(appmod)
    c = TestClient(appmod.app)
    r = c.get("/forecast/site/malpe").json()
    assert r["name"] == "Malpe (Udupi)" and len(r["prob_alert"]) == 28
    assert c.get("/forecast/site/nowhere").status_code == 404
    en = c.get("/bulletin/malpe").text
    kn = c.get("/bulletin/malpe", params={"lang": "kn"}).text
    assert len(en) <= 160 and len(kn) <= 140 and "ಮಲ್ಪೆ" in kn
