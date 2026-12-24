"""
FastAPI Server for FireGuard AI: Harmonization, XGBoost, RL & Cesium 3D Earth
"""

import os
from pathlib import Path
from fastapi import FastAPI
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

from .spatial_index import spatial_index
from .data_generator import get_all_hotspots
from .db import db_manager
from .app.api import intelligence_router, start_background_workers
from .app.core.paths import FRONTEND_DIR
from .app.api.routes_database import router as database_router
from .app.api.routes_harmonizer import router as harmonizer_router
from .app.api.routes_forecast import router as forecast_router
from .app.api.routes_live_sync import router as live_sync_router
from .app.api.routes_dispatch import router as dispatch_router
from .app.api.routes_telemetry import router as telemetry_router
from .app.api.routes_scenario import router as scenario_router
from .app.api.routes_chat import router as chat_router
from .app.api.routes_dataset import router as dataset_router
from .app.api.routes_geocode import router as geocode_router
from .app.api.routes_hotspots import router as hotspots_router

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

app.include_router(hotspots_router)

app.include_router(dataset_router)

app.include_router(geocode_router)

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
