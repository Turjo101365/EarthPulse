"""PostgreSQL status, sync and queries."""

from fastapi import APIRouter, Query

from ...data_generator import get_all_hotspots
from ...db import db_manager

router = APIRouter()


# =========================================================================
# 0. PostgreSQL & pgvector Database Endpoints
# =========================================================================
@router.get("/api/db/status")
async def get_db_status():
    """Returns PostgreSQL connection health, table counts, and pgvector state."""
    return db_manager.get_stats()


@router.post("/api/db/sync")
async def sync_hotspots_to_db():
    """Persists active in-memory FIRMS satellite detections to PostgreSQL."""
    spots = get_all_hotspots()
    count = db_manager.sync_hotspots(spots)
    return {"status": "SUCCESS", "synced_count": count, "stats": db_manager.get_stats()}


@router.get("/api/db/hotspots")
async def query_db_hotspots(
    north: float = Query(90.0),
    south: float = Query(-90.0),
    east: float = Query(180.0),
    west: float = Query(-180.0),
    min_frp: float = Query(0.0),
    limit: int = Query(2000)
):
    """Direct SQL spatial bounding-box query from PostgreSQL."""
    results = db_manager.query_bbox(north, south, east, west, min_frp, limit)
    return {"count": len(results), "hotspots": results}
