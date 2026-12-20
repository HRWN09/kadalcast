"""KadalCast REST API.

Run:  uvicorn kadalcast.api.app:app --reload
Docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import json
import os
import threading
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from kadalcast.config import ARTIFACTS_DIR, REGIONS, ROOT, SITE_INFO

FORECAST_DIR = Path(os.environ.get("KADALCAST_FORECAST_DIR", ROOT / "forecast_out"))
EVENTS_DIR = ARTIFACTS_DIR / "events"

app = FastAPI(
    title="KadalCast API",
    version="1.0.0",
    description="Marine-heatwave nowcasts and 4-week probabilistic forecasts for the Arabian Sea and the "
    "Karnataka coast, driven by NOAA OISST v2.1 satellite SST.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])
_refresh_lock = threading.Lock()


class PointForecast(BaseModel):
    issued: str
    lat: float
    lon: float
    grid_lat: float
    grid_lon: float
    leads: list[int]
    target_dates: list[str]
    ssta_mean: list[float]
    ssta_sd: list[float]
    prob_mhw: list[float]
    prob_strong: list[float]


def _load_meta() -> dict:
    p = FORECAST_DIR / "latest.json"
    if not p.exists():
        raise HTTPException(503, "No forecast has been generated yet. POST /forecast/refresh or run "
                                 "`python -m kadalcast.forecast`.")
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def _grids(mtime: float) -> dict:
    with np.load(FORECAST_DIR / "latest_grids.npz") as z:
        return {k: z[k] for k in z.files}


def grids() -> dict:
    p = FORECAST_DIR / "latest_grids.npz"
    if not p.exists():
        raise HTTPException(503, "No forecast grids available.")
    return _grids(p.stat().st_mtime)


@app.get("/health")
def health():
    ok = (FORECAST_DIR / "latest.json").exists()
    return {"status": "ok", "forecast_available": ok, "issued": _load_meta()["issued"] if ok else None}


@app.get("/forecast/latest")
def forecast_latest():
    """Full latest forecast summary: regions, named sites, climate indices."""
    return _load_meta()


@app.get("/forecast/point", response_model=PointForecast)
def forecast_point(lat: float = Query(..., ge=0, le=28), lon: float = Query(..., ge=50, le=78)):
    """Forecast at the nearest ocean grid cell to (lat, lon)."""
    from kadalcast.forecast import nearest_cell

    g = grids()
    meta = _load_meta()
    r, c = nearest_cell(lat, lon, g["lats"], g["lons"], ~g["land"].astype(bool))
    f = lambda a: [round(float(v), 3) for v in a[:, r, c]]
    return PointForecast(issued=meta["issued"], lat=lat, lon=lon, grid_lat=float(g["lats"][r]),
                         grid_lon=float(g["lons"][c]), leads=meta["leads"], target_dates=meta["target_dates"],
                         ssta_mean=f(g["mu"]), ssta_sd=f(g["sigma"]), prob_mhw=f(g["p_mhw"]),
                         prob_strong=f(g["p_strong"]))


@app.get("/forecast/region/{name}")
def forecast_region(name: str):
    meta = _load_meta()
    if name not in meta["regions"]:
        raise HTTPException(404, f"unknown region; choose from {list(REGIONS)}")
    return {"issued": meta["issued"], "region": name, "bounds": REGIONS[name], "leads": meta["leads"],
            "target_dates": meta["target_dates"], **meta["regions"][name]}


@app.get("/forecast/grid")
def forecast_grid(lead: int = Query(14, ge=1, le=28), field: str = Query("p_mhw", pattern="^(p_mhw|p_strong|mu|sigma)$"),
                  stride: int = Query(1, ge=1, le=8)):
    """Gridded field for one lead (nulls on land). Use stride>1 for a lighter payload."""
    g = grids()
    k = list(g["leads"]).index(lead)
    a = g[field][k][::stride, ::stride].astype(float)
    a[g["land"][::stride, ::stride].astype(bool)] = np.nan
    return {"lead": lead, "field": field, "lats": g["lats"][::stride].tolist(), "lons": g["lons"][::stride].tolist(),
            "values": [[None if not np.isfinite(v) else round(v, 3) for v in row] for row in a]}


@app.get("/forecast/map.png")
def forecast_map(kind: str = Query("outlook", pattern="^(outlook|now)$")):
    p = FORECAST_DIR / f"{kind}.png"
    if not p.exists():
        raise HTTPException(404, "map not generated")
    return FileResponse(p, media_type="image/png")


@app.get("/sites")
def sites():
    return {k: {"name": v[0], "name_kn": v[1], "state": v[2], "lat": v[3], "lon": v[4]} for k, v in SITE_INFO.items()}


@app.get("/forecast/site/{site_id}")
def forecast_site(site_id: str):
    """Full 28-day forecast for a named harbour / reef (see /sites)."""
    meta = _load_meta()
    if site_id not in meta["sites"]:
        raise HTTPException(404, f"unknown site; choose from {list(meta['sites'])}")
    return {"issued": meta["issued"], "status": meta.get("status"), "data_age_days": meta.get("data_age_days"),
            "target_dates": meta["target_dates"], **meta["sites"][site_id]}


@app.get("/bulletin/{site_id}", response_class=PlainTextResponse)
def bulletin(site_id: str, lang: str = Query("en", pattern="^(en|kn)$")):
    """SMS-length text bulletin (English <=160 chars; Kannada <=140 chars) for forwarding by SMS/WhatsApp."""
    from kadalcast.bulletin import make_text

    meta = _load_meta()
    if site_id not in meta["sites"]:
        raise HTTPException(404, "unknown site")
    return make_text(meta, site_id, lang)


@app.get("/history/events/{region}")
def history_events(region: str, min_duration: int = 5, limit: int = Query(50, le=500)):
    """Observed marine-heatwave events (Hobday et al. 2016) for a region, 1982 to present."""
    p = EVENTS_DIR / f"{region}_events.csv"
    if not p.exists():
        raise HTTPException(404, f"no event catalogue for {region}")
    df = pd.read_csv(p)
    df = df[df.duration_days >= min_duration].sort_values("start", ascending=False).head(limit)
    return {"region": region, "n_events": len(df), "events": df.to_dict(orient="records")}


@app.get("/model/metrics")
def model_metrics():
    p = ARTIFACTS_DIR / "metrics.json"
    if not p.exists():
        raise HTTPException(404, "metrics not computed")
    return json.loads(p.read_text(encoding="utf-8"))


@app.post("/forecast/refresh")
def forecast_refresh():
    """Fetch the newest satellite days from NOAA (AWS) and regenerate the forecast (~30-60 s)."""
    from kadalcast.forecast import run

    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(409, "refresh already running")
    try:
        meta = run(FORECAST_DIR)
    finally:
        _refresh_lock.release()
    _grids.cache_clear()
    return {"issued": meta["issued"], "runtime_sec": meta["runtime_sec"]}
