"""Load test of the KadalCast REST API (2 uvicorn workers) with concurrent clients.

Usage: python field/api_load_test.py [n_requests] [concurrency]
Writes docs/field/api_results.json
"""
import asyncio
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
C = int(sys.argv[2]) if len(sys.argv) > 2 else 64
PORT = 8011


async def main():
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "kadalcast.api.app:app", "--port", str(PORT),
                             "--workers", "2", "--log-level", "warning"], cwd=ROOT, env=os.environ.copy())
    base = f"http://127.0.0.1:{PORT}"
    async with httpx.AsyncClient(timeout=30) as c:
        for _ in range(100):
            try:
                if (await c.get(base + "/health")).status_code == 200:
                    break
            except httpx.HTTPError:
                await asyncio.sleep(0.2)
        rnd = random.Random(0)
        paths = []
        for i in range(N):
            k = i % 4
            if k == 0:
                paths.append(f"/forecast/point?lat={rnd.uniform(5, 25):.2f}&lon={rnd.uniform(55, 75):.2f}")
            elif k == 1:
                paths.append("/forecast/site/" + rnd.choice(["malpe", "mangaluru", "karwar", "kochi", "netrani"]))
            elif k == 2:
                paths.append("/bulletin/malpe?lang=" + rnd.choice(["en", "kn"]))
            else:
                paths.append("/forecast/region/karnataka_coast")
        lat, errors = [], 0
        sem = asyncio.Semaphore(C)

        async def hit(p):
            nonlocal errors
            async with sem:
                t = time.perf_counter()
                try:
                    r = await c.get(base + p)
                    if r.status_code != 200:
                        errors += 1
                except httpx.HTTPError:
                    errors += 1
                lat.append((time.perf_counter() - t) * 1000)

        t0 = time.perf_counter()
        await asyncio.gather(*(hit(p) for p in paths))
        wall = time.perf_counter() - t0
    proc.terminate()
    lat.sort()
    res = {"requests": N, "concurrency": C, "workers": 2, "cpu": os.cpu_count(), "errors": errors,
           "throughput_rps": round(N / wall, 1), "p50_ms": round(lat[len(lat) // 2], 1),
           "p95_ms": round(lat[int(len(lat) * 0.95)], 1), "p99_ms": round(lat[int(len(lat) * 0.99)], 1)}
    (ROOT / "docs" / "field").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "field" / "api_results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res))


asyncio.run(main())
