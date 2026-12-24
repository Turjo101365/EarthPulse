"""Fire hotspots and their statistics."""

import json
import time
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from ...data_generator import clear_all_hotspots
from ...spatial_index import spatial_index
from ..core.live import active_websockets
from ..telemetry import metrics_manager

router = APIRouter()


@router.get("/api/stats/global")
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


@router.get("/api/firms/analytics")
async def get_firms_analytics(
    time_range: str = Query("24h", description="Time range: 24h, 48h, 7d, day_0, day_1..day_6")
):
    """
    Returns global environmental analytics modeled after NASA FIRMS:
    total burned area, carbon emissions (CO2 & CH4), global energy release,
    top country leaderboard, and 7-day trend.
    """
    return spatial_index.get_firms_analytics(time_range=time_range)


@router.get("/api/hotspots")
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


@router.post("/api/hotspots/clear")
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


@router.get("/api/hotspots/{hotspot_id}")
async def get_hotspot_detail(hotspot_id: str):
    """
    Returns comprehensive ML telemetry for a specific hotspot.
    """
    for p in spatial_index.hotspots:
        if p["id"] == hotspot_id:
            return p
    raise HTTPException(status_code=404, detail="Hotspot not found")
