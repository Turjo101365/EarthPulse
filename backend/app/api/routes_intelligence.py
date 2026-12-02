"""
REST API for the harmonization, ML, RL, multi-agent, alert and report engines.

Long-running work (FIRMS refresh, model training, RL training) runs in background
threads; poll the matching /status endpoint. Plain `def` endpoints run in
FastAPI's threadpool, so CPU-bound calls do not block the event loop.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from ..analytics.service import REGION_BBOXES, intelligence_service as intel, resolve_region
from ..analytics.weather import nasa_power_weather

router = APIRouter(tags=["intelligence"])

JOBS: Dict[str, Dict[str, Any]] = {}
_jobs_lock = threading.Lock()


def _run_job(name: str, fn, *args, **kwargs) -> Dict[str, Any]:
    with _jobs_lock:
        if JOBS.get(name, {}).get("status") == "RUNNING":
            return {"job": name, **JOBS[name]}
        JOBS[name] = {"status": "RUNNING", "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def target():
        try:
            result = fn(*args, **kwargs)
            JOBS[name] = {**JOBS[name], "status": "DONE", "result": result}
        except Exception as exc:
            JOBS[name] = {**JOBS[name], "status": "ERROR", "error": str(exc)}
        JOBS[name]["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    threading.Thread(target=target, daemon=True, name=f"job-{name}").start()
    return {"job": name, **JOBS[name]}


def _region(region: Optional[str]):
    """Accepts a known region name or 'north,south,east,west'."""
    if not region:
        return None, None
    parts = region.split(",")
    if len(parts) == 4:
        try:
            n, s, e, w = (float(p) for p in parts)
            return "Custom bounding box", {"north": n, "south": s, "east": e, "west": w}
        except ValueError:
            pass
    name, bbox = resolve_region(region)
    if not bbox:
        raise HTTPException(404, f"Unknown region '{region}'. Use one of {sorted(REGION_BBOXES)} or 'north,south,east,west'.")
    return name, bbox


def _kw(window: str) -> Dict[str, Any]:
    if window not in ("24h", "7d"):
        raise HTTPException(400, "window must be 24h or 7d")
    if window == "7d" and os.getenv("EARTHPULSE_LITE", "").lower() in ("1", "true", "yes"):
        window = "24h"  # the 7-day feed needs ~2 GB RAM; lite deployments serve 24 h only
    return {"window": window, "download": os.getenv("FIRMS_AUTO_DOWNLOAD", "true").lower() in ("1", "true", "yes")}


# ---------------------------------------------------------------------- #
# Harmonization & data
# ---------------------------------------------------------------------- #
@router.get("/api/intel/regions")
def list_regions():
    return {"regions": {k: v for k, v in sorted(REGION_BBOXES.items())}}


@router.post("/api/intel/refresh")
def refresh(window: str = Query("24h"), time_window_min: float = Query(120.0, ge=10, le=720)):
    """Downloads the latest FIRMS NRT feeds and re-runs harmonization (background)."""
    _kw(window)
    return _run_job(f"refresh_{window}", intel.harmonize, window=window, download=True,
                    time_window_min=time_window_min, refresh=True)


@router.get("/api/intel/status")
def intel_status():
    return {**intel.status(), "jobs": {k: {kk: vv for kk, vv in v.items() if kk != "result"} for k, v in JOBS.items()}}


@router.get("/api/intel/summary")
def summary(region: Optional[str] = None, window: str = "24h"):
    name, bbox = _region(region)
    return {"region": name or "Global", **intel.summary(bbox=bbox, **_kw(window))}


@router.get("/api/intel/calendar")
def calendar(region: Optional[str] = None, window: str = "24h"):
    name, bbox = _region(region)
    return {"region": name or "Global", **intel.calendar(bbox=bbox, **_kw(window))}


@router.get("/api/intel/sensors")
def sensors(region: Optional[str] = None, window: str = "24h"):
    name, bbox = _region(region)
    return {"region": name or "Global", **intel.sensor_comparison(bbox=bbox, **_kw(window))}


@router.get("/api/intel/harmonization")
def harmonization(window: str = "24h", evaluate: bool = False):
    h = intel.harmonize(**_kw(window))
    out = {"source": h["source"], "computed_at": h["computed_at"], "compute_seconds": h["compute_seconds"], "metrics": h["metrics"]}
    if evaluate:
        from ..harmonizer.matching import evaluate_matcher
        out["controlled_benchmark"] = evaluate_matcher(h["detections"])
    return out


@router.get("/api/intel/events")
def events(region: Optional[str] = None, window: str = "24h", match_type: Optional[str] = None,
           min_frp: float = 0.0, limit: int = Query(2000, ge=1, le=20000)):
    _, bbox = _region(region)
    evs = intel.events(bbox=bbox, **_kw(window))
    if match_type:
        evs = [e for e in evs if e["match_type"] == match_type.upper()]
    if min_frp:
        evs = [e for e in evs if e["harmonized_frp"] >= min_frp]
    evs = sorted(evs, key=lambda e: -e["harmonized_frp"])[:limit]
    return {"count": len(evs), "events": evs}


@router.get("/api/intel/points")
def points(window: str = "24h", limit: int = Query(3000, ge=100, le=20000)):
    """
    Compact, spatially representative sample of harmonized events for map/globe rendering:
    [[lat, lon, harmonized_frp, type], ...] where type 0 = MODIS+VIIRS, 1 = MODIS only, 2 = VIIRS only.
    The strongest 10 % are always included; the rest is a seeded uniform sample.
    """
    import random
    evs = intel.events(**_kw(window))
    code = {"MODIS+VIIRS": 0, "MODIS_ONLY": 1, "VIIRS_ONLY": 2}
    if len(evs) > limit:
        ranked = sorted(evs, key=lambda e: -e["harmonized_frp"])
        top = ranked[: limit // 10]
        rest = random.Random(7).sample(ranked[limit // 10:], limit - len(top))
        evs = top + rest
    return {"count": len(evs), "points": [[round(e["latitude"], 3), round(e["longitude"], 3),
                                           round(e["harmonized_frp"], 1), code.get(e["match_type"], 3)] for e in evs]}


@router.get("/api/intel/risk-zones")
def risk_zones(region: Optional[str] = None, window: str = "24h", top_k: int = Query(15, ge=1, le=100)):
    name, bbox = _region(region)
    return {"region": name or "Global", **intel.risk_zones(bbox=bbox, top_k=top_k, **_kw(window))}


@router.get("/api/weather")
def weather(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180)):
    w = nasa_power_weather(lat, lon)
    if not w:
        raise HTTPException(503, "NASA POWER unavailable")
    return w


# ---------------------------------------------------------------------- #
# ML engine
# ---------------------------------------------------------------------- #
def _train_ml(models: str, window: str):
    from ..ml.activity_forecaster import activity_forecaster
    from ..ml.hotspot_classifier import hotspot_classifier
    h = intel.harmonize(window=window, download=True)
    out = {"source": h["source"], "window": window}
    if "rf" in models:
        out["random_forest"] = hotspot_classifier.train(h["detections"])
    if "gru" in models:
        out["gru"] = activity_forecaster.train(h["events"])
    return out


@router.post("/api/ml/advanced/train")
def train_ml(models: str = "rf,gru", window: str = "7d"):
    """Trains the Random Forest classifier and GRU forecaster (background). 7d window recommended."""
    _kw(window)
    return _run_job("ml_train", _train_ml, models, window)


@router.get("/api/ml/advanced/status")
def ml_status():
    from ..ml.activity_forecaster import activity_forecaster
    from ..ml.hotspot_classifier import hotspot_classifier
    return {
        "models": {
            "xgboost_fire_risk": {"status": "AVAILABLE", "endpoint": "/api/ml/forecast"},
            "random_forest_hotspot_classifier": hotspot_classifier.meta or {"status": "NOT_TRAINED"},
            "gru_activity_forecaster": activity_forecaster.meta or {"status": "NOT_TRAINED"},
            "isolation_forest_anomaly": {"status": "FIT_ON_DEMAND", "endpoint": "/api/ml/anomalies"},
        },
        "job": {k: v for k, v in JOBS.get("ml_train", {}).items() if k != "result"},
    }


@router.get("/api/ml/anomalies")
def anomalies(region: Optional[str] = None, window: str = "24h", top_k: int = Query(20, ge=1, le=100),
              injection_test: bool = False):
    from ..ml.anomaly_detector import detect_anomalies, injection_test as inj
    name, bbox = _region(region)
    evs = intel.events(bbox=bbox, **_kw(window))
    out = {"region": name or "Global", **detect_anomalies(evs, top_k=top_k)}
    if injection_test:
        out["injection_test"] = inj(evs)
    return out


@router.get("/api/ml/activity-forecast")
def activity_forecast(region: Optional[str] = None, window: str = "7d", top_k: int = Query(15, ge=1, le=100)):
    from ..ml.activity_forecaster import activity_forecaster
    name, bbox = _region(region)
    return {"region": name or "Global", **activity_forecaster.forecast(intel.events(bbox=bbox, **_kw(window)), top_k=top_k)}


@router.get("/api/ml/hotspot-classes")
def hotspot_classes(region: Optional[str] = None, window: str = "24h", limit: int = Query(500, ge=1, le=5000)):
    from collections import Counter
    from ..harmonizer.fire_calendar import in_bbox
    from ..ml.hotspot_classifier import hotspot_classifier
    if not hotspot_classifier.is_trained:
        raise HTTPException(409, "Random Forest not trained. POST /api/ml/advanced/train first.")
    name, bbox = _region(region)
    h = intel.harmonize(**_kw(window))
    dets = [d for d in h["detections"] if in_bbox(d, bbox)]
    labels = hotspot_classifier.classify(dets, context_dets=h["detections"])
    return {"region": name or "Global", "counts": dict(Counter(l["class"] for l in labels)),
            "samples": labels[:limit], "model": hotspot_classifier.meta}


# ---------------------------------------------------------------------- #
# RL engine
# ---------------------------------------------------------------------- #
@router.get("/api/rl/v2/status")
def rl_status():
    from ..rl.engine import rl_engine
    return rl_engine.status()


@router.post("/api/rl/v2/train")
def rl_train(algo: str = Query("dqn", pattern="^(dqn|ppo)$"), steps: Optional[int] = Query(None, ge=1000, le=2_000_000)):
    from ..rl.engine import rl_engine
    return _run_job(f"rl_train_{algo}", rl_engine.train, algo, steps)


@router.post("/api/rl/v2/benchmark")
def rl_benchmark(episodes: int = Query(100, ge=5, le=1000)):
    from ..rl.engine import rl_engine
    return rl_engine.benchmark(episodes=episodes)


@router.get("/api/rl/v2/recommend")
def rl_recommend(region: Optional[str] = None, window: str = "24h", clusters: int = Query(10, ge=2, le=10),
                 teams: int = Query(3, ge=1, le=8)):
    from ..rl.engine import rl_engine
    name, bbox = _region(region)
    evs = intel.events(bbox=bbox, **_kw(window))
    if not evs:
        raise HTTPException(404, "No fire events in this region.")
    top = max(evs, key=lambda e: e["harmonized_frp"])
    w = nasa_power_weather(top["latitude"], top["longitude"], timeout=8.0)
    return {"region": name or "Global", **rl_engine.recommend(evs, n_clusters=clusters, n_teams=teams, weather=w)}


# ---------------------------------------------------------------------- #
# Multi-agent AI
# ---------------------------------------------------------------------- #
class AgentChatPayload(BaseModel):
    message: str
    conversationId: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    model: Optional[str] = None
    language: Optional[str] = None


@router.post("/api/agent/chat")
def agent_chat(payload: AgentChatPayload):
    if not payload.message.strip():
        raise HTTPException(400, "message must not be empty")
    from ..agents import agent_runtime
    return agent_runtime.run(payload.message, context=payload.context, model=payload.model, language=payload.language)


@router.get("/api/agent/graph")
def agent_graph():
    from ..agents import agent_runtime
    return agent_runtime.describe()


@router.get("/api/agent/runs")
def agent_runs(limit: int = Query(20, ge=1, le=50)):
    from ..agents import agent_runtime
    return {"runs": list(agent_runtime.recent)[:limit]}


# ---------------------------------------------------------------------- #
# RAG (hybrid retriever)
# ---------------------------------------------------------------------- #
@router.get("/api/rag/v2/status")
def rag_status():
    from ..rag.hybrid import hybrid_retriever
    return hybrid_retriever.build()


@router.get("/api/rag/v2/search")
def rag_search_v2(q: str = Query(..., min_length=2), top_k: int = Query(5, ge=1, le=20)):
    from ..rag.hybrid import hybrid_retriever
    return {"query": q, "hits": hybrid_retriever.search(q, top_k=top_k)}


@router.get("/api/rag/v2/answer")
def rag_answer(q: str = Query(..., min_length=2)):
    from ..rag.hybrid import hybrid_retriever
    res = hybrid_retriever.answer(q)
    return {"query": q, "answer": res.get("answer"), "citations": res.get("citations"),
            "confidence": res.get("confidence"), "refused": res.get("answer") is None}


@router.get("/api/rag/v2/eval")
def rag_eval():
    from ..rag.evaluation import evaluate
    return evaluate()


@router.post("/api/rag/v2/reindex")
def rag_reindex():
    from ..rag.hybrid import hybrid_retriever
    return hybrid_retriever.build(force=True)


# ---------------------------------------------------------------------- #
# Alerts & reports
# ---------------------------------------------------------------------- #
@router.get("/api/alerts")
def alerts(region: Optional[str] = None, severity: Optional[str] = None):
    from ..alerts.engine import alert_engine
    name, bbox = _region(region)
    res = alert_engine.evaluate(bbox=bbox)
    if severity:
        res["alerts"] = [a for a in res["alerts"] if a["severity"] == severity.lower()]
    return {"region": name or "Global", **res}


@router.get("/api/reports/fire-summary")
def fire_report(region: Optional[str] = None, format: str = Query("html", pattern="^(html|md|markdown|json)$"),
                include_rl: bool = True):
    from ..reports.builder import build_fire_report
    name, bbox = _region(region)
    rep = build_fire_report(name, bbox, fmt=format, include_rl=include_rl)
    if format == "html":
        return HTMLResponse(rep)
    if format in ("md", "markdown"):
        return PlainTextResponse(rep, media_type="text/markdown")
    return rep


# ---------------------------------------------------------------------- #
# Background FIRMS ingestion worker
# ---------------------------------------------------------------------- #
_worker_started = False


def start_background_workers():
    """Refreshes FIRMS NRT feeds every FIRMS_REFRESH_HOURS (default 3; 0 disables)."""
    global _worker_started
    hours = float(os.getenv("FIRMS_REFRESH_HOURS", "3") or 0)
    if _worker_started or hours <= 0:
        return
    _worker_started = True

    def autoload_globe():
        """Fills the 3D globe / Earth Impact index with real FIRMS NRT detections if no dataset was loaded."""
        if os.getenv("FIRMS_AUTOLOAD_GLOBE", "true").lower() not in ("1", "true", "yes"):
            return
        from ...data_generator import get_all_hotspots
        from ...spatial_index import spatial_index
        if get_all_hotspots():
            return
        from ..harmonizer.firms_loader import load_all_firms_data
        from ...ml_harmonization import harmonizer
        per_sensor = int(os.getenv("FIRMS_GLOBE_SAMPLES_PER_SENSOR", "5000"))
        raw, stats = load_all_firms_data(download_if_missing=True, max_samples_per_sensor=per_sensor)
        if raw:
            spatial_index.load_hotspots([harmonizer.harmonize_detection(r) for r in raw])
            print(f"[firms-worker] Globe loaded with {len(raw)} live FIRMS detections: {stats}")

    def loop():
        try:
            autoload_globe()
        except Exception as exc:
            print(f"[firms-worker] globe autoload failed: {exc}")
        while True:
            try:
                intel.harmonize(window="24h", download=True, refresh=True)
                # 7-day history feeds the GRU forecaster and the multi-day calendar
                if os.getenv("EARTHPULSE_LITE", "").lower() not in ("1", "true", "yes"):
                    intel.harmonize(window="7d", download=True, refresh=True)
                print("[firms-worker] FIRMS 24h + 7d feeds refreshed and harmonized.")
            except Exception as exc:
                print(f"[firms-worker] refresh failed: {exc}")
            time.sleep(hours * 3600)

    threading.Thread(target=loop, daemon=True, name="firms-refresh-worker").start()
