"""Field test of the operational pipeline under poor conditions, against the real NOAA bucket on AWS.

Scenarios: cold start, daily incremental update, flaky link (25% of connections dropped), slow 2G link
(250 kbps, simulated by pacing each download), offline, and a single-core / single-thread "old laptop" run.
Writes docs/field/pipeline_results.json.

Usage: python field/pipeline_field_test.py
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "field" / "pipeline_results.json"


def fresh_cache() -> Path:
    d = Path(tempfile.mkdtemp(prefix="kc_cache_"))
    os.environ["KADALCAST_CACHE"] = str(d)
    return d


def main() -> None:
    from kadalcast import daycache

    res: dict = {}
    real_get = requests.get

    # 1) Cold start on a normal connection
    cache = fresh_cache()
    t0 = time.time()
    rep = daycache.sync()
    res["cold_start"] = {"days_fetched": len(rep.fetched), "failed": len(rep.failed),
                         "downloaded_mb": round(rep.bytes_downloaded / 1e6, 1), "wall_s": round(time.time() - t0, 1),
                         "cache_on_disk_mb": round(sum(p.stat().st_size for p in cache.glob("*.npz")) / 1e6, 2)}
    print("cold", res["cold_start"], flush=True)

    # 2) Daily incremental update: drop the newest day, as if NOAA just published it
    newest = daycache.cached_days()[-1]
    (cache / f"oisst_{newest}.npz").unlink()
    t0 = time.time()
    rep = daycache.sync()
    res["daily_update"] = {"days_fetched": len(rep.fetched), "downloaded_mb": round(rep.bytes_downloaded / 1e6, 2),
                           "wall_s": round(time.time() - t0, 1)}
    print("daily", res["daily_update"], flush=True)

    # 3) Same daily update over a 2G link (250 kbps), paced by bytes received
    (cache / f"oisst_{newest}.npz").unlink()

    def slow_get(url, *a, **k):
        r = real_get(url, *a, **k)
        if url.endswith(".nc"):
            time.sleep(len(r.content) / 31_250)  # 250 kbps
        return r

    requests.get = slow_get
    t0 = time.time()
    rep = daycache.sync()
    requests.get = real_get
    res["daily_update_2g"] = {"link": "250 kbps (simulated)", "days_fetched": len(rep.fetched),
                              "downloaded_mb": round(rep.bytes_downloaded / 1e6, 2), "wall_s": round(time.time() - t0, 1)}
    print("2g", res["daily_update_2g"], flush=True)

    # 4) Flaky link: 25% of connections dropped, cold cache
    shutil.rmtree(cache, ignore_errors=True)
    cache = fresh_cache()
    rnd = random.Random(7)
    drops = {"n": 0}

    def flaky_get(url, *a, **k):
        if url.endswith(".nc") and rnd.random() < 0.25:
            drops["n"] += 1
            raise requests.ConnectionError("simulated dropped connection")
        return real_get(url, *a, **k)

    requests.get = flaky_get
    t0 = time.time()
    rep = daycache.sync()
    requests.get = real_get
    try:
        _, _, _, info = daycache.assemble_window()
        window_ok = True
    except daycache.InsufficientData as e:
        info, window_ok = {"error": str(e)}, False
    res["flaky_25pct"] = {"connections_dropped": drops["n"], "days_fetched": len(rep.fetched), "days_failed": len(rep.failed),
                          "wall_s": round(time.time() - t0, 1), "window_usable": window_ok, "window_info": info}
    print("flaky", res["flaky_25pct"], flush=True)

    # 5) Forecast runs: offline, and on one core with one thread (old laptop)
    env = {**os.environ, "KADALCAST_CACHE": str(cache)}
    out = Path(tempfile.mkdtemp(prefix="kc_fc_"))
    for name, cmd, extra in [
        ("forecast_offline_4threads", [sys.executable, "-m", "kadalcast.forecast", "--offline", "--out", str(out)], {}),
        ("forecast_offline_1core_1thread",
         ["taskset", "-c", "0", sys.executable, "-m", "kadalcast.forecast", "--offline", "--out", str(out)],
         {"KADALCAST_THREADS": "1", "OMP_NUM_THREADS": "1"}),
    ]:
        p = subprocess.run([sys.executable, str(ROOT / "field" / "measure.py"), "--", *cmd], env={**env, **extra},
                           capture_output=True, text=True)
        m = json.loads(p.stdout.strip().splitlines()[-1])
        res[name] = {"exit": m["exit"], "wall_s": m["wall_s"], "peak_rss_mb": m["peak_rss_mb"]}
        print(name, res[name], flush=True)
    meta = json.loads((out / "latest.json").read_text(encoding="utf-8"))
    res["forecast_offline_status"] = {"issued": meta["issued"], "status": meta["status"], "network_ok":
                                      meta["connectivity"]["network_ok"]}
    shutil.rmtree(cache, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
