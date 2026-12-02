"""
LangChain tools over the EarthPulse engines.

Each tool returns plain JSON-serialisable dicts so the same functions serve the
LangGraph agents, LLM tool-calling and the REST API. Inputs use optional bounding
boxes (north/south/east/west in degrees).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

try:
    from langchain_core.tools import tool
    HAS_LANGCHAIN = True
except ImportError:  # graceful fallback: plain functions
    HAS_LANGCHAIN = False

    def tool(fn=None, **_kw):  # type: ignore
        return fn if fn is not None else (lambda f: f)

from ..analytics.service import intelligence_service as intel
from ..analytics.weather import nasa_power_weather


def _bbox(north: Optional[float], south: Optional[float], east: Optional[float], west: Optional[float],
          country: Optional[str] = None):
    if None in (north, south, east, west):
        return None
    out = {"north": north, "south": south, "east": east, "west": west}
    if country:
        out["country"] = country  # points must also fall inside this country's border
    return out


@tool
def satellite_summary(north: Optional[float] = None, south: Optional[float] = None,
                      east: Optional[float] = None, west: Optional[float] = None, country: Optional[str] = None) -> Dict[str, Any]:
    """Counts of raw MODIS/VIIRS detections and harmonized fire events, FRP statistics and the strongest events in an optional bounding box."""
    return intel.summary(bbox=_bbox(north, south, east, west, country))


@tool
def compare_sensors(north: Optional[float] = None, south: Optional[float] = None,
                    east: Optional[float] = None, west: Optional[float] = None, country: Optional[str] = None) -> Dict[str, Any]:
    """Compares MODIS and VIIRS detections (counts, satellites, FRP distribution, day/night) and returns matcher metrics."""
    return intel.sensor_comparison(bbox=_bbox(north, south, east, west, country))


@tool
def fire_activity_calendar(north: Optional[float] = None, south: Optional[float] = None,
                           east: Optional[float] = None, west: Optional[float] = None, country: Optional[str] = None) -> Dict[str, Any]:
    """Daily and monthly harmonized burning-activity calendar split by MODIS+VIIRS, MODIS-only and VIIRS-only events."""
    return intel.calendar(bbox=_bbox(north, south, east, west, country))


@tool
def fire_risk_zones(north: Optional[float] = None, south: Optional[float] = None,
                    east: Optional[float] = None, west: Optional[float] = None, top_k: int = 10, country: Optional[str] = None) -> Dict[str, Any]:
    """Ranks H3 cells by an activity-based risk index (Low / Medium / High / Very High)."""
    return intel.risk_zones(bbox=_bbox(north, south, east, west, country), top_k=top_k)


@tool
def fire_anomalies(north: Optional[float] = None, south: Optional[float] = None,
                   east: Optional[float] = None, west: Optional[float] = None, top_k: int = 10, country: Optional[str] = None) -> Dict[str, Any]:
    """Isolation Forest anomalies (unusual cell-days) and point FRP spikes among harmonized events."""
    from ..ml.anomaly_detector import detect_anomalies
    return detect_anomalies(intel.events(bbox=_bbox(north, south, east, west, country)), top_k=top_k)


@tool
def activity_forecast(north: Optional[float] = None, south: Optional[float] = None,
                      east: Optional[float] = None, west: Optional[float] = None, top_k: int = 10, country: Optional[str] = None) -> Dict[str, Any]:
    """Next-24h fire event forecast per region (GRU over hourly history, persistence fallback)."""
    from ..ml.activity_forecaster import activity_forecaster
    return activity_forecaster.forecast(intel.events(bbox=_bbox(north, south, east, west, country)), top_k=top_k)


@tool
def classify_hotspots(north: Optional[float] = None, south: Optional[float] = None,
                      east: Optional[float] = None, west: Optional[float] = None, country: Optional[str] = None) -> Dict[str, Any]:
    """Random Forest classification of raw detections into vegetation fire / possible false detection / other thermal anomaly."""
    from collections import Counter
    from ..harmonizer.fire_calendar import in_bbox
    from ..ml.hotspot_classifier import hotspot_classifier
    if not hotspot_classifier.is_trained:
        return {"status": "NOT_TRAINED", "detail": "Train via POST /api/ml/advanced/train"}
    h = intel.harmonize()
    bbox = _bbox(north, south, east, west, country)
    dets = [d for d in h["detections"] if in_bbox(d, bbox)][:20000]
    labels = hotspot_classifier.classify(dets, context_dets=h["detections"])
    return {"status": "OK", "classified": len(labels), "counts": dict(Counter(l["class"] for l in labels)),
            "model": {k: hotspot_classifier.meta.get(k) for k in ("macro_f1", "labels", "split")}}


@tool
def response_plan(north: Optional[float] = None, south: Optional[float] = None,
                  east: Optional[float] = None, west: Optional[float] = None,
                  n_clusters: int = 10, n_teams: int = 3, country: Optional[str] = None) -> Dict[str, Any]:
    """Simulated emergency-response allocation: runs DQN/PPO and baseline policies on the strongest fires in the area."""
    from ..rl.engine import rl_engine
    events = intel.events(bbox=_bbox(north, south, east, west, country))
    if not events:
        return {"status": "NO_DATA"}
    top = max(events, key=lambda e: e["harmonized_frp"])
    weather = nasa_power_weather(top["latitude"], top["longitude"], timeout=8.0)
    return rl_engine.recommend(events, n_clusters=n_clusters, n_teams=n_teams, weather=weather)


@tool
def search_nasa_docs(query: str, top_k: int = 4) -> Dict[str, Any]:
    """Answers from the NASA MODIS/VIIRS/FIRMS and EarthPulse knowledge base (hybrid RAG) with numbered citations."""
    from ..rag.hybrid import hybrid_retriever
    res = hybrid_retriever.answer(query, top_k=top_k)
    return {"answer": res.get("answer"), "citations": res.get("citations", []),
            "passages": [{"title": h["title"], "section": h.get("section"), "source": h.get("source"),
                          "content": h["content"][:600]} for h in res.get("hits", [])[:top_k]]}


@tool
def point_weather(latitude: float, longitude: float) -> Dict[str, Any]:
    """Latest NASA POWER daily temperature, humidity, wind and precipitation for a point."""
    return nasa_power_weather(latitude, longitude) or {"status": "UNAVAILABLE"}


ALL_TOOLS = [satellite_summary, compare_sensors, fire_activity_calendar, fire_risk_zones, fire_anomalies,
             activity_forecast, classify_hotspots, response_plan, search_nasa_docs, point_weather]


def call(tool_obj, **kwargs):
    """Invokes a LangChain tool (or plain function) with keyword arguments."""
    if HAS_LANGCHAIN and hasattr(tool_obj, "invoke"):
        return tool_obj.invoke(kwargs)
    return tool_obj(**kwargs)


def describe_tools() -> List[Dict[str, str]]:
    out = []
    for t in ALL_TOOLS:
        name = getattr(t, "name", None) or getattr(t, "__name__", "tool")
        out.append({"name": name, "description": getattr(t, "description", None) or (t.__doc__ or "")})
    return out
