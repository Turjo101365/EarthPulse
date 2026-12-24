"""MODIS and VIIRS harmonization."""

import time

from fastapi import APIRouter

from ...spatial_index import spatial_index
from ..harmonizer import get_real_satellite_detections, HarmonizationPipeline
from ..telemetry import metrics_manager

router = APIRouter()


# =========================================================================
# 2. Harmonization Subsystem Endpoints
# =========================================================================
@router.get("/api/harmonizer/pipeline")
async def get_harmonizer_status():
    """
    Returns metadata and statistics on the 5-node harmonization state machine.
    """
    return {
        "status": "OPERATIONAL",
        "nodes": [
            {"id": "node_1", "name": "node_ingest_and_validate", "description": "NASA FIRMS feed validation & cloud/water false-positive elimination"},
            {"id": "node_2", "name": "node_spatial_h3_matching", "description": "H3 hexagonal grid indexing at Resolution 8/9"},
            {"id": "node_3", "name": "node_temporal_window_match", "description": "KDTree temporal coincidence matching (±30 min)"},
            {"id": "node_4", "name": "node_duplicate_clustering_and_frp", "description": "DBSCAN clustering (eps=1000m) & calibrated FRP: 0.65*VIIRS + 0.35*MODIS"},
            {"id": "node_5", "name": "node_feature_synthesis", "description": "ECMWF weather vectors (RH, Temp, 10m Wind U/V) & DEM slopes"}
        ],
        "active_catalog_size": len(spatial_index.hotspots),
        "calibrated_formula": "FRP_harmonized = 0.65 * FRP_viirs + 0.35 * FRP_modis",
        "h3_resolution_default": 8
    }


@router.post("/api/harmonizer/run")
async def trigger_harmonization():
    """
    Manually triggers the 5-node harmonization pipeline to refresh active fire records.
    """
    t0 = time.time()
    modis, viirs = get_real_satellite_detections(limit_per_sensor=1500)
    pipeline = HarmonizationPipeline()
    state = pipeline.run(modis, viirs)

    # Update spatial index catalog
    spatial_index.load_hotspots(state.postgis_record)
    duration_ms = round((time.time() - t0) * 1000, 1)

    # Record metrics
    metrics_manager.record_query(duration_ms)
    total_frp = sum(p["harmonized_frp"] for p in state.postgis_record)
    metrics_manager.update_frp(total_frp)

    return {
        "status": "SUCCESS",
        "duration_ms": duration_ms,
        "metadata": state.metadata,
        "total_harmonized_hotspots": len(state.postgis_record),
    }
