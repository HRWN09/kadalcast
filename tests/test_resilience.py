"""Weak-connectivity behaviour of the operational pipeline: caching, flaky downloads, gaps, offline fallback."""
import json

import numpy as np
import pandas as pd
import pytest

from kadalcast import daycache
from kadalcast.config import ARTIFACTS_DIR, INDEX_BOXES

HAS_MODEL = bool(list(ARTIFACTS_DIR.glob("kadalcast_unet*.onnx")))


def _keys(n, end="2026-12-18"):
    days = pd.date_range(end=end, periods=n, freq="D")
    return {d.strftime("%Y%m%d"): f"data/v2.1/avhrr/{d:%Y%m}/oisst-avhrr-v02r01.{d:%Y%m%d}.nc" for d in days}


def _fake_fetch(fail_rate=0.0, seed=0):
    rng = np.random.default_rng(seed)
    from kadalcast.data.build import load_climatology
    from kadalcast.mhw.climatology import doy366

    clim = load_climatology()

    def fetch(key):
        if rng.random() < fail_rate:
            raise ConnectionError("simulated dropped connection")
        d = pd.Timestamp(key.split(".")[-2][:8])
        sst = clim["clim"][doy366([d])[0] - 1] + 0.5
        return sst.astype(np.float32), {k: 28.0 for k in INDEX_BOXES}, 1_500_000
    return fetch


@pytest.fixture()
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("KADALCAST_CACHE", str(tmp_path / "cache"))
    return tmp_path / "cache"


def test_incremental_sync_downloads_only_new_days(cache):
    keys = _keys(95)
    lister = lambda y: {k: v for k, v in keys.items() if k.startswith(str(y))}  # noqa: E731
    r1 = daycache.sync(list_fn=lister, fetch_fn=_fake_fetch(), today=pd.Timestamp("2026-12-20").date())
    assert len(r1.fetched) == 90 and r1.bytes_downloaded == 90 * 1_500_000
    r2 = daycache.sync(list_fn=lister, fetch_fn=_fake_fetch(), today=pd.Timestamp("2026-12-20").date())
    assert r2.fetched == [] and r2.bytes_downloaded == 0  # nothing new -> nothing downloaded


def test_flaky_network_never_crashes_and_gaps_are_bounded(cache):
    keys = _keys(90)
    lister = lambda y: {k: v for k, v in keys.items() if k.startswith(str(y))}  # noqa: E731
    rep = daycache.sync(list_fn=lister, fetch_fn=_fake_fetch(fail_rate=0.3, seed=1),
                        today=pd.Timestamp("2026-12-20").date())
    assert rep.network_ok and 0 < len(rep.failed) < 90  # some days failed, run completed
    # a later sync on a better connection fills the holes
    rep2 = daycache.sync(list_fn=lister, fetch_fn=_fake_fetch(), today=pd.Timestamp("2026-12-20").date())
    assert sorted(rep2.fetched) == sorted(rep.failed)
    dates, sst, raw, info = daycache.assemble_window()
    assert len(dates) == 90 and info["interpolated_days"] == 0


def test_short_gap_interpolated_long_gap_rejected(cache):
    keys = _keys(90)
    lister = lambda y: {k: v for k, v in keys.items() if k.startswith(str(y))}  # noqa: E731
    daycache.sync(list_fn=lister, fetch_fn=_fake_fetch(), today=pd.Timestamp("2026-12-20").date())
    days = daycache.cached_days()
    for d in days[50:53]:  # 3-day hole -> interpolated
        (cache / f"oisst_{d}.npz").unlink()
    _, sst, _, info = daycache.assemble_window()
    assert info["interpolated_days"] == 3 and np.isfinite(sst[51][~np.isnan(sst[0])]).all()
    (cache / f"oisst_{days[53]}.npz").unlink()  # now a 4-day hole -> refuse
    with pytest.raises(daycache.InsufficientData):
        daycache.assemble_window()


def test_no_network_at_all_is_reported_not_raised(cache):
    def dead(_):
        raise ConnectionError("no route to host")
    rep = daycache.sync(list_fn=dead)
    assert rep.network_ok is False and rep.errors


@pytest.mark.skipif(not HAS_MODEL, reason="model artifact not present")
def test_offline_forecast_from_cache_and_stale_fallback(cache, tmp_path):
    from kadalcast.forecast import run

    keys = _keys(90)
    lister = lambda y: {k: v for k, v in keys.items() if k.startswith(str(y))}  # noqa: E731
    daycache.sync(list_fn=lister, fetch_fn=_fake_fetch(), today=pd.Timestamp("2026-12-20").date())
    out = tmp_path / "fc"
    meta = run(out, offline=True, make_plots=False)  # no network calls at all
    assert meta["issued"] == "2026-12-18" and meta["connectivity"]["network_ok"] is False
    for s in meta["bulletins"].values():
        assert len(s["en"]) <= 160 and len(s["kn"]) <= 140
    # wipe the cache: the previous forecast must still be served, flagged stale
    for p in cache.glob("*.npz"):
        p.unlink()
    meta2 = run(out, offline=True, make_plots=False)
    assert meta2["status"]["state"] == "stale" and meta2["issued"] == "2026-12-18"
    assert json.loads((out / "latest.json").read_text(encoding="utf-8"))["status"]["state"] == "stale"


def test_bulletins_fit_sms_limits():
    from kadalcast.bulletin import is_gsm7, make_text

    meta = {"issued": "2026-12-18", "sites": {"malpe": {
        "name": "Malpe (Udupi)", "name_kn": "ಮಲ್ಪೆ (ಉಡುಪಿ)", "now_sst": 31.24, "now_ssta": 2.51, "now_level": "warning",
        "prob_mhw": [1.0] * 28, "prob_alert": [0.99] * 28}}}
    en, kn = make_text(meta, "malpe", "en"), make_text(meta, "malpe", "kn")
    assert len(en) <= 160 and is_gsm7(en)
    assert len(kn) <= 140 and "ಮಲ್ಪೆ" in kn
