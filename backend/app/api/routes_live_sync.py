"""Live sync with the NASA FIRMS feed."""

import time

from fastapi import APIRouter, Query

from ...spatial_index import spatial_index

router = APIRouter()


@router.post("/api/firms/sync-live")
async def sync_live_firms_feed(
    max_samples_per_sensor: int = Query(5000, ge=100, le=50000, description="Sample limit per satellite instrument")
):
    """
    Fetches real-time NASA FIRMS observations (MODIS Terra/Aqua, VIIRS Suomi-NPP & NOAA-20)
    and loads them into the active spatial index for live 3D Earth visualization.
    """
    t0 = time.time()
    from ..harmonizer.firms_loader import load_all_firms_data
    from ...ml_harmonization import harmonizer

    raw_records, stats = load_all_firms_data(
        download_if_missing=True,
        max_samples_per_sensor=max_samples_per_sensor
    )

    # Harmonize records
    harmonized_list = [harmonizer.harmonize_detection(r) for r in raw_records]
    spatial_index.load_hotspots(harmonized_list)

    duration_ms = round((time.time() - t0) * 1000, 1)
    return {
        "status": "SUCCESS",
        "synced_hotspots": len(harmonized_list),
        "sensor_breakdown": stats,
        "duration_ms": duration_ms
    }
