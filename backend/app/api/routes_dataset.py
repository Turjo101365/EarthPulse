"""The user's own dataset."""

import json
import logging
import time
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...data_generator import dataset_path, get_dataset_info, load_user_dataset
from ...spatial_index import spatial_index
from ..core.live import active_websockets
from ..telemetry import metrics_manager

router = APIRouter()


logger = logging.getLogger("earthpulse")


class LoadDatasetPayload(BaseModel):
    file_path: Optional[str] = None


@router.get("/api/dataset/status")
async def get_dataset_status_endpoint():
    """
    Returns current status and metadata of user custom dataset.
    """
    return get_dataset_info()


@router.post("/api/dataset/load")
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
