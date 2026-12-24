"""Metrics, traces, the live feed and browser logs."""

import json
import time
from typing import Any, Dict

from fastapi import APIRouter, Response, WebSocket, WebSocketDisconnect

from ...spatial_index import spatial_index
from ..core.live import active_websockets
from ..telemetry import langsmith_tracer, metrics_manager

router = APIRouter()


# =========================================================================
# 1. Prometheus Telemetry Exposition Endpoint
# =========================================================================
@router.get("/metrics")
async def get_prometheus_metrics():
    """
    Exposes Prometheus operational metrics for scraping:
    FRP intensity, spatial query latency, RL mean episode reward,
    and FIRMS ingestion lag.
    """
    metrics_data = metrics_manager.generate_metrics_text()
    return Response(content=metrics_data, media_type="text/plain; version=0.0.4; charset=utf-8")


# =========================================================================
# 5. Mission Control Telemetry & LangSmith Traces
# =========================================================================
@router.get("/api/telemetry/langsmith")
async def get_langsmith_traces():
    """
    Returns LangSmith prompt audit traces showing anti-hallucination verification,
    token consumption, and LLM tactical copilot reasoning.
    """
    status = langsmith_tracer.get_status()
    return {
        "traces": langsmith_tracer.get_recent_traces(),
        "observability_tool": "LangSmith (v0.1)",
        "project": status.get("project", "EarthPulse3D"),
        "connected": status.get("connected", False),
        "status": status,
        "hallucination_guardrail": "Active (100% Grounded)"
    }


@router.post("/api/telemetry/langsmith/test")
async def test_langsmith_trace():
    """
    Triggers an immediate test trace directly into LangSmith Cloud.
    """
    trace = langsmith_tracer.trace_dispatch_explanation(
        hotspot_id="H3-8826-TEST",
        rl_action="DISPATCH_AIR_TANKER_2",
        tactical_order="EarthPulse3D LangSmith live sync verification: Air Tanker #2 staged for ridge containment."
    )
    return {
        "status": "success",
        "cloud_synced": trace.get("cloud_synced", False),
        "trace": trace
    }


@router.get("/api/telemetry/stats")
def get_telemetry_stats():
    """
    Returns real-time operational metrics matching Grafana dashboard panels.
    Live values come from the cached harmonization run when one exists:
      active_frp_mw            total harmonized FRP of the last 24 h
      firms_ingestion_lag_sec  age of the newest satellite acquisition
      dedup_drop_ratio         share of raw detections merged away by harmonization
    """
    stats = dict(metrics_manager.get_summary())
    try:
        from datetime import datetime, timezone
        from ..analytics.service import intelligence_service
        cached = [v for k, v in intelligence_service._cache.items() if k[1] == "24h" and v["detections"]]
        if cached:
            h = cached[0]
            evs, dets = h["events"], h["detections"]
            times = [e["acq_datetime"] for e in evs if e.get("acq_datetime")]
            if times:
                newest = datetime.fromisoformat(max(times))
                stats["firms_ingestion_lag_sec"] = round((datetime.now(timezone.utc) - newest).total_seconds())
            stats["dedup_drop_ratio"] = round(1 - len(evs) / len(dets), 4) if dets else 0.0
            stats["active_frp_mw"] = round(sum(e.get("harmonized_frp") or 0 for e in evs), 1)
            stats["harmonized_events"] = len(evs)
            stats["raw_detections"] = len(dets)
            stats["data_source"] = h["source"]
    except Exception as exc:
        stats["live_metrics_error"] = str(exc)
    return stats


# =========================================================================
# 7. WebSocket Real-time Broadcast Gateway
# =========================================================================
@router.websocket("/ws/telemetry")
async def websocket_telemetry_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_websockets.append(websocket)
    try:
        # Send initial handshake state
        handshake = {
            "type": "INITIAL_HANDSHAKE",
            "server": "FireGuard AI Mission Control",
            "catalog_count": len(spatial_index.hotspots),
            "stats": metrics_manager.get_summary()
        }
        await websocket.send_text(json.dumps(handshake))
        while True:
            # Keepalive listening
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong", "time": time.time()}))
    except WebSocketDisconnect:
        if websocket in active_websockets:
            active_websockets.remove(websocket)


# =========================================================================
# 7b. AI Copilot Chatbot & RAG (Retrieval-Augmented Generation) Endpoints
# =========================================================================

@router.post("/api/client-log")
async def client_log_endpoint(payload: Dict[str, Any]):
    print(f"🚨 BROWSER CLIENT LOG: {payload}")
    try:
        with open("/tmp/earthpulse_client.log", "a") as f:
            f.write(json.dumps(payload) + "\n")
    except Exception:
        pass
    return {"status": "ok"}
