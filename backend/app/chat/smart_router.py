"""
Smart chat router: sends each PulseAI question to the engine that answers it best.

  copilot      greetings, web/news search, and science / documentation questions
               ("what is FRP", "MODIS vs VIIRS difference") -> curated RAG answers
  navigate     "fly to X" / "আমাজনে যাও" with a known region -> instant fly-to plus
               a one-line live summary of that region
  agent        anything about live data: counts, regions, risk, comparisons,
               anomalies, forecasts, response plans, reports -> LangGraph agents
               grounded in harmonized NASA FIRMS data
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

from .intent_router import intent_router

DEFINITIONAL = re.compile(
    r"\b(what\s+is|what\s+are|what's|explain|define|definition|meaning|difference|how\s+does|how\s+do|why\s+does|"
    r"ki\b|keno|kivabe|mane)\b|কী|কি\s|কেন|কিভাবে|কীভাবে|মানে|ব্যাখ্যা|পার্থক্য", re.I)
DATA_WORDS = re.compile(
    r"\b(how\s+many|count|number\s+of|today|now|current|latest|active|risk|hotspots?\s+in|fires?\s+in|"
    r"compare|comparison|anomal|unusual|spike|forecast|predict|trend|plan|dispatch|emergency|respon|"
    r"alert|report|top|highest|most|where|koyta|koto|kothay)\b|কয়টা|কতগুলো|কত|কোথায়|ঝুঁকি|তুলনা|পরিকল্পনা|সতর্ক|রিপোর্ট|আজ|এখন",
    re.I)
NAVIGATE = re.compile(
    r"\b(fly\s+to|go\s+to|take\s+me\s+to|zoom\s+(in\s+)?to|navigate\s+to|show\s+me\s+the\s+map\s+of|niye\s+jao|cholo)\b|যাও|নিয়ে\s*চলো|নিয়ে\s*যাও|দেখাও",
    re.I)


def _region(message: str, context: Optional[Dict[str, Any]]) -> Tuple[Optional[str], Optional[Dict[str, float]]]:
    from ..analytics.service import resolve_region
    return resolve_region(message)


def decide(message: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    intent = intent_router.classify_intent(message)
    region_name, bbox = _region(message, context)
    data = bool(DATA_WORDS.search(message))
    definitional = bool(DEFINITIONAL.search(message))
    nav = bool(NAVIGATE.search(message))

    if intent in ("conversational", "web_search"):
        route = "copilot"
    elif nav and region_name and not data:
        route = "navigate"
    elif intent == "action" and not data and not region_name:
        route = "copilot"           # fly to a city / place the copilot geocodes
    elif definitional and not data and not region_name:
        route = "copilot"           # science / documentation question
    elif data or region_name or intent in ("live_data", "ml_prediction", "hybrid"):
        route = "agent"
    else:
        route = "copilot"
    return {"route": route, "intent": intent, "region": region_name, "bbox": bbox}


def navigate_response(message: str, region_name: str, bbox: Dict[str, float], language: str) -> Dict[str, Any]:
    from ..analytics.service import intelligence_service
    lat = (bbox["north"] + bbox["south"]) / 2
    lon = (bbox["east"] + bbox["west"]) / 2
    span_km = max(abs(bbox["north"] - bbox["south"]) * 111, 50)
    alt = int(min(8e6, span_km * 1800))
    try:
        s = intelligence_service.summary(bbox=bbox)
        n, frp = s["harmonized_events"], s["frp_total_mw"]
    except Exception:
        n, frp = None, None
    if language in ("bn", "banglish"):
        text = f"🚀 **{region_name}**-এ যাচ্ছি।"
        if n is not None:
            text += f"\n\nগত ২৪ ঘণ্টায় এখানে **{n:,}টি** সমন্বিত আগুনের ঘটনা, মোট FRP **{frp:,.0f} MW**।"
        text += "\n\n💡 আরও জানতে জিজ্ঞেস করুন: *এখানে ঝুঁকি কেমন?*"
    else:
        text = f"🚀 Flying to **{region_name}**."
        if n is not None:
            text += f"\n\nLast 24 h: **{n:,}** harmonized fire events, total FRP **{frp:,.0f} MW**."
        text += "\n\n💡 Ask next: *What is the fire risk here?*"
    action = {"type": "fly_to_coords", "label": f"Fly to {region_name}", "params": {"lat": lat, "lon": lon, "alt": alt}}
    return {"answer": text, "reply": text, "action": action, "sources": [],
            "metadata": {"intent": "navigate", "modelUsed": "EarthPulse navigator", "region": region_name}}
