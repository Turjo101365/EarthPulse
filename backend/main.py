"""
FastAPI Server for FireGuard AI: Harmonization, XGBoost, RL & Cesium 3D Earth
"""

import logging
import os
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Load environment configuration from .env
try:
    from dotenv import load_dotenv
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path)
except Exception as e:
    print(f"Notice: .env loading skipped ({e})")

from pydantic import BaseModel
from .spatial_index import spatial_index
from .data_generator import dataset_path, get_all_hotspots, load_user_dataset, get_dataset_info, clear_all_hotspots
from .app.telemetry import metrics_manager
from .db import db_manager
from .app.api import intelligence_router, start_background_workers
from .app.core.paths import FRONTEND_DIR
from .app.core.live import active_websockets
from .app.api.routes_database import router as database_router
from .app.api.routes_harmonizer import router as harmonizer_router
from .app.api.routes_forecast import router as forecast_router
from .app.api.routes_live_sync import router as live_sync_router
from .app.api.routes_dispatch import router as dispatch_router
from .app.api.routes_telemetry import router as telemetry_router
from .app.api.routes_scenario import router as scenario_router
from .app.api.routes_chat import router as chat_router

logger = logging.getLogger("earthpulse")

app = FastAPI(
    title="FireGuard AI: NASA Multi-Sensor Wildfire Mission Control",
    description="Dual-sensor harmonization (MODIS+VIIRS), XGBoost spatial spread forecast, PPO RL autonomous dispatch & Grafana telemetry",
    version="2.0.0",
)

# Enable CORS for external development access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Harmonization v3, ML/RL engines, LangGraph agents, alerts and reports
app.include_router(intelligence_router)

@app.on_event("startup")
async def startup_db_connection():
    """Initializes PostgreSQL connection and attempts initial sync if active."""
    try:
        connected = db_manager.connect()
        if connected:
            print("PostgreSQL connection established successfully.")
            spots = get_all_hotspots()
            if spots:
                db_manager.sync_hotspots(spots)
        else:
            print("Notice: PostgreSQL not connected (running in in-memory mode).")

        # Verify pgvector document store
        from .app.db.postgres import db_manager as pg_db
        if pg_db.get_document_count() == 0:
            print("Notice: RAG documents empty in DB. Ingesting knowledge base...")
            from .app.rag.ingest import ingestion_pipeline
            ingestion_pipeline.ingest_all_knowledge()
    except Exception as e:
        print(f"Notice: DB startup skipped ({e})")

    # Periodic NASA FIRMS NRT refresh + harmonization (FIRMS_REFRESH_HOURS, 0 disables)
    start_background_workers()

app.include_router(database_router)

app.include_router(telemetry_router)

app.include_router(harmonizer_router)

app.include_router(forecast_router)

app.include_router(live_sync_router)

app.include_router(dispatch_router)

app.include_router(scenario_router)

app.include_router(chat_router)

# =========================================================================
# 8. Core Hotspot & Geospatial Endpoints (Preserving 100% Backward Compatibility)
# =========================================================================
@app.get("/api/config")
async def get_client_config():
    """
    Returns client-side configuration loaded securely from backend .env.
    """
    return {
        "google_earth_api_key": os.getenv("GOOGLE_EARTH_API_KEY", ""),
        "version": "2.0.0",
        "grafana_url": os.getenv("GRAFANA_URL", "http://localhost:3000/d/fireguard-ops"),
    }

@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "total_hotspots_catalog": len(spatial_index.hotspots),
        "version": "2.0.0",
        "subsystems": {
            "harmonizer": "active",
            "xgboost_ml": "trained",
            "rl_ppo": "ready",
            "prometheus_metrics": "exporting"
        }
    }

@app.get("/api/stats/global")
async def get_global_stats():
    """
    Returns global aggregate stats across the entire Earth.
    """
    return {
        "lod": {
            "level": 1,
            "name": "Global Overview",
            "description": "Earth Whole-Globe Baseline",
            "altitude_km": 15000.0,
        },
        "summary": spatial_index.global_summary,
    }

@app.get("/api/firms/analytics")
async def get_firms_analytics(
    time_range: str = Query("24h", description="Time range: 24h, 48h, 7d, day_0, day_1..day_6")
):
    """
    Returns global environmental analytics modeled after NASA FIRMS:
    total burned area, carbon emissions (CO2 & CH4), global energy release,
    top country leaderboard, and 7-day trend.
    """
    return spatial_index.get_firms_analytics(time_range=time_range)

@app.get("/api/hotspots")
async def get_visible_hotspots(
    north: float = Query(90.0, ge=-90.0, le=90.0, description="Northern latitude boundary"),
    south: float = Query(-90.0, ge=-90.0, le=90.0, description="Southern latitude boundary"),
    east: float = Query(180.0, ge=-180.0, le=180.0, description="Eastern longitude boundary"),
    west: float = Query(-180.0, ge=-180.0, le=180.0, description="Western longitude boundary"),
    altitude: float = Query(10000000.0, ge=100.0, description="Camera altitude above ground in meters"),
    sensor: str = Query("ALL", description="Sensor filter: ALL, MODIS, or VIIRS"),
    min_frp: float = Query(0.0, ge=0.0, description="Minimum Fire Radiative Power (MW)"),
    time_range: str = Query("24h", description="Time range: 24h, 48h, 7d, day_0..day_6"),
    daynight: str = Query("ALL", description="Satellite pass: ALL, D (day), N (night)"),
    date: Optional[str] = Query(None, description="Detection date ISO string"),
):
    """
    Primary camera-driven endpoint.
    Called whenever Cesium camera moves or zooms.
    Filters by visible bounding box and returns appropriate LOD items and dynamic summary stats.
    """
    t0 = time.time()
    result = spatial_index.query(
        north=north,
        south=south,
        east=east,
        west=west,
        altitude=altitude,
        sensor_filter=sensor.upper(),
        min_frp=min_frp,
        time_range=time_range,
        daynight=daynight.upper(),
    )
    query_latency_ms = (time.time() - t0) * 1000.0
    metrics_manager.record_query(query_latency_ms)
    return result

@app.post("/api/hotspots/clear")
async def clear_all_hotspots_endpoint():
    """
    Clears all active fire hotspots from the in-memory spatial index and active store.
    """
    clear_all_hotspots()
    spatial_index.load_hotspots([])
    metrics_manager.update_frp(0.0)

    payload = {
        "type": "HOTSPOTS_CLEARED",
        "message": "All fire hotspot data cleared",
        "catalog_count": 0
    }
    for ws in list(active_websockets):
        try:
            await ws.send_text(json.dumps(payload))
        except Exception:
            pass

    return {
        "status": "SUCCESS",
        "message": "All hotspots successfully removed",
        "total_hotspots_catalog": 0
    }

class LoadDatasetPayload(BaseModel):
    file_path: Optional[str] = None

@app.get("/api/dataset/status")
async def get_dataset_status_endpoint():
    """
    Returns current status and metadata of user custom dataset.
    """
    return get_dataset_info()

@app.post("/api/dataset/load")
async def load_user_dataset_endpoint(payload: Optional[LoadDatasetPayload] = None):
    """
    Loads user custom wildfire dataset (from specified path or auto-detected in backend/data/).
    Updates spatial index and informs connected 3D clients.
    """
    t0 = time.time()
    file_path = payload.file_path if payload else None
    try:
        records = load_user_dataset(file_path=str(dataset_path(file_path)) if file_path else None)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Dataset file not found in backend/data/.") from None
    except Exception as e:
        logger.warning("Dataset %s could not be loaded: %s", file_path, e)
        raise HTTPException(status_code=400, detail="The dataset file could not be read. Use CSV, JSON or GeoJSON.") from None

    spatial_index.load_hotspots(records)
    total_frp = sum(p.get("harmonized_frp", 0.0) for p in records)
    metrics_manager.update_frp(total_frp)

    info = get_dataset_info()
    ws_payload = {
        "type": "DATASET_LOADED",
        "message": f"User dataset loaded: {len(records)} records",
        "catalog_count": len(records),
        "dataset_info": info
    }
    for ws in list(active_websockets):
        try:
            await ws.send_text(json.dumps(ws_payload))
        except Exception:
            pass

    return {
        "status": "SUCCESS",
        "duration_ms": round((time.time() - t0) * 1000, 1),
        "total_loaded": len(records),
        "dataset": info
    }

GEOCODE_CACHE = {}

@app.get("/api/geocode")
async def geocode_query(q: str = Query(..., min_length=2, description="Place or region query")):
    """
    Geocodes arbitrary locations worldwide with OpenStreetMap Photon API.
    """
    clean_q = q.strip().lower()
    if clean_q in GEOCODE_CACHE:
        return {"query": q, "results": GEOCODE_CACHE[clean_q]}

    url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(q)}&limit=6"
    req = urllib.request.Request(url, headers={"User-Agent": "EarthPulse3D/2.0"})
    results = []
    try:
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            data = json.loads(resp.read().decode())
            for feat in data.get("features", []):
                props = feat.get("properties", {})
                coords = feat.get("geometry", {}).get("coordinates", [0, 0])
                name = props.get("name") or props.get("city") or props.get("country")
                if not name:
                    continue
                country = props.get("country", "")
                state = props.get("state", "")
                type_ = props.get("type", "place")

                if type_ in ("country",):
                    alt = 3500000
                elif type_ in ("state", "administrative"):
                    alt = 900000
                elif type_ in ("city", "town"):
                    alt = 120000
                else:
                    alt = 60000

                label = f"{name}"
                if state and state != name:
                    label += f", {state}"
                if country and country != name:
                    label += f", {country}"

                results.append({
                    "name": label,
                    "short_name": name,
                    "country": country,
                    "lon": coords[0],
                    "lat": coords[1],
                    "alt": alt,
                    "type": type_
                })
        GEOCODE_CACHE[clean_q] = results
    except Exception as e:
        return {"query": q, "results": [], "error": str(e)}

    return {"query": q, "results": results}

@app.get("/api/hotspots/{hotspot_id}")
async def get_hotspot_detail(hotspot_id: str):
    """
    Returns comprehensive ML telemetry for a specific hotspot.
    """
    for p in spatial_index.hotspots:
        if p["id"] == hotspot_id:
            return p
    raise HTTPException(status_code=404, detail="Hotspot not found")

# Serve frontend static assets
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.api_route("/", methods=["GET", "HEAD"])
async def serve_index():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Frontend not found, please check frontend/index.html"}

@app.api_route("/impact", methods=["GET", "HEAD"])
@app.api_route("/analytics", methods=["GET", "HEAD"])
async def serve_impact_page():
    page_path = os.path.join(FRONTEND_DIR, "impact.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

@app.api_route("/architecture", methods=["GET", "HEAD"])
async def serve_architecture_page():
    page_path = os.path.join(FRONTEND_DIR, "architecture.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

@app.api_route("/rl", methods=["GET", "HEAD"])
async def serve_rl_page():
    page_path = os.path.join(FRONTEND_DIR, "rl.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

@app.api_route("/grafana", methods=["GET", "HEAD"])
async def serve_grafana_page():
    # The Grafana Ops page was retired; send old links to the Response AI page.
    from fastapi.responses import RedirectResponse
    return RedirectResponse("/#rl")

@app.api_route("/langsmith", methods=["GET", "HEAD"])
async def serve_langsmith_page():
    page_path = os.path.join(FRONTEND_DIR, "langsmith.html")
    if os.path.exists(page_path):
        return FileResponse(page_path)
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8050, reload=True)
