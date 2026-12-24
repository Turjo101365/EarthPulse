"""Health check and client settings."""

import os

from fastapi import APIRouter

from ...spatial_index import spatial_index

router = APIRouter()


# =========================================================================
# 8. Core Hotspot & Geospatial Endpoints (Preserving 100% Backward Compatibility)
# =========================================================================
@router.get("/api/config")
async def get_client_config():
    """
    Returns client-side configuration loaded securely from backend .env.
    """
    return {
        "google_earth_api_key": os.getenv("GOOGLE_EARTH_API_KEY", ""),
        "version": "2.0.0",
        "grafana_url": os.getenv("GRAFANA_URL", "http://localhost:3000/d/fireguard-ops"),
    }


@router.get("/api/health")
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
