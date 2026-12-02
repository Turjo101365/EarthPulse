"""
Agent nodes for the LangGraph workflow.

  supervisor  -> decides which specialist agents run (LLM structured output, with
                 a keyword router fallback) and resolves the region of interest
  satellite   -> MODIS/VIIRS counts, harmonization metrics, activity calendar
  prediction  -> risk zones, anomalies, 24h activity forecast, hotspot classes, weather
  rl          -> simulated resource allocation (DQN/PPO vs baselines)
  research    -> NASA documentation retrieval (RAG)
  report      -> evidence-grounded answer + map action + chart payloads

Every node appends a timing record to state["trace"]; with LANGSMITH_TRACING and
LANGSMITH_API_KEY set, LangGraph also streams the full run tree to LangSmith.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional

from . import tools as T
from .llm import get_chat_model
from .state import AGENTS, AgentState
from ..analytics.service import bbox_around, resolve_region


def _timed(name: str):
    def deco(fn):
        def wrapper(state: AgentState) -> Dict[str, Any]:
            t0 = time.time()
            try:
                out = fn(state) or {}
                status = "ok"
            except Exception as exc:  # one failing agent must not kill the run
                out = {"errors": [f"{name}: {exc}"]}
                status = "error"
            out.setdefault("trace", [])
            out["trace"] = out["trace"] + [{"node": name, "ms": round((time.time() - t0) * 1000, 1), "status": status}]
            return out
        wrapper.__name__ = f"{name}_node"
        return wrapper
    return deco


# ---------------------------------------------------------------------- #
# Supervisor
# ---------------------------------------------------------------------- #
ROUTES = {
    "prediction": [r"risk", r"predict", r"forecast", r"anomal", r"unusual", r"spike", r"trend", r"why",
                   r"classif", r"false", r"next 24", r"jhuki", r"ঝুঁকি", r"পূর্বাভাস", r"অস্বাভাবিক", r"purbabhash"],
    "rl": [r"respon", r"dispatch", r"team", r"resource", r"allocat", r"emergency", r"simulat", r"attention",
           r"evacuat", r"plan\b", r"rl\b", r"dqn", r"ppo", r"জরুরি", r"দল", r"songsthan", r"team pathao"],
    "research": [r"what is", r"what are", r"explain", r"how does", r"how do", r"document", r"guide", r"algorithm",
                 r"differen", r"defin", r"mcd14", r"vnp14", r"vj114", r"frp\b", r"resolution", r"product",
                 r"ki\b", r"keno", r"kivabe", r"কী", r"কেন", r"কিভাবে", r"ব্যাখ্যা"],
    "satellite": [r"fire", r"hotspot", r"modis", r"viirs", r"detect", r"compare", r"calendar", r"show", r"where",
                  r"how many", r"count", r"today", r"week", r"active", r"agun", r"আগুন", r"হটস্পট"],
}


def keyword_plan(q: str, has_region: bool) -> List[str]:
    ql = q.lower()
    plan = [a for a in ("satellite", "prediction", "rl", "research") if any(re.search(p, ql) for p in ROUTES[a])]
    if has_region and "satellite" not in plan:
        plan.insert(0, "satellite")
    if ("prediction" in plan or "rl" in plan) and "satellite" not in plan:
        plan.insert(0, "satellite")
    return plan or ["satellite", "research"]


def _region_from_text(question: str, context: Optional[Dict[str, Any]]):
    name, bbox = resolve_region(question)
    if bbox:
        return name, bbox
    m = re.search(r"\b(?:in|at|near|around|over)\s+([A-Z][\w\- ]{2,40})", question)
    if m:
        try:
            from ..chat.geocoding_service import geocoding_service
            g = geocoding_service.geocode(m.group(1).strip())
            if g:
                half = max(25.0, min(1500.0, (g.get("alt") or 300000) / 2000.0))
                return g.get("short_name") or m.group(1), bbox_around(g["lat"], g["lon"], half)
        except Exception:
            pass
    b = (context or {}).get("bounds") or (context or {}).get("bbox")
    if isinstance(b, dict) and {"north", "south", "east", "west"} <= set(b) and \
            re.search(r"\b(here|this (area|region|view)|visible|viewport|ekhane|এখানে)\b", question.lower()):
        return "Current viewport", {k: float(b[k]) for k in ("north", "south", "east", "west")}
    return None, None


@_timed("supervisor")
def supervisor(state: AgentState) -> Dict[str, Any]:
    q = state["question"]
    region_name, bbox = _region_from_text(q, state.get("context"))
    plan = keyword_plan(q, bbox is not None)
    reason = "keyword router"

    llm = get_chat_model(state.get("model"), temperature=0)
    if llm is not None:
        try:
            from pydantic import BaseModel, Field

            class Route(BaseModel):
                agents: List[str] = Field(description="subset of: satellite, prediction, rl, research, in execution order")
                reason: str = Field(description="one sentence")

            routed = llm.with_structured_output(Route).invoke(
                "You route questions for a NASA MODIS/VIIRS wildfire analysis platform.\n"
                "Agents: satellite (detections, harmonization, MODIS vs VIIRS, fire calendar), "
                "prediction (risk zones, anomalies, 24h forecast, hotspot classification, weather), "
                "rl (simulated emergency resource allocation), research (NASA documentation RAG).\n"
                "Pick the minimal set needed. Questions may be English, Bangla or Banglish.\n"
                f"Question: {q}"
            )
            chosen = [a for a in routed.agents if a in AGENTS]
            if chosen:
                if ("prediction" in chosen or "rl" in chosen) and "satellite" not in chosen:
                    chosen.insert(0, "satellite")
                plan, reason = chosen, f"LLM router: {routed.reason}"
        except Exception as exc:
            reason = f"keyword router (LLM routing failed: {type(exc).__name__})"

    return {"plan": plan, "plan_reason": reason, "region_name": region_name, "bbox": bbox, "cursor": 0}


def next_agent(state: AgentState) -> str:
    plan, i = state.get("plan", []), state.get("cursor", 0)
    return plan[i] if i < len(plan) else "report"


def _bb(state: AgentState) -> Dict[str, Any]:
    b = state.get("bbox") or {}
    out = {k: b.get(k) for k in ("north", "south", "east", "west")}
    if b.get("country"):
        out["country"] = b["country"]
    return out


# ---------------------------------------------------------------------- #
# Specialists
# ---------------------------------------------------------------------- #
@_timed("satellite")
def satellite_agent(state: AgentState) -> Dict[str, Any]:
    bb = _bb(state)
    summary = T.call(T.satellite_summary, **bb)
    cal = T.call(T.fire_activity_calendar, **bb)
    ev: Dict[str, Any] = {"satellite_summary": summary, "fire_calendar": {"daily": cal["daily"], "summary": cal["summary"]}}
    if re.search(r"compar|modis|viirs|sensor|harmoni", state["question"].lower()):
        cmp = T.call(T.compare_sensors, **bb)
        ev["sensor_comparison"] = {"sensors": cmp["sensors"], "matching": {
            k: cmp["matching"].get(k) for k in ("modis_match_rate_coobserved", "viirs_match_rate_coobserved",
                                                 "mean_match_distance_km", "mean_time_gap_min", "frp_calibration", "events")}}
    markers = [{"lat": e["latitude"], "lon": e["longitude"], "label": f"{e['harmonized_frp']} MW", "kind": "event"}
               for e in summary.get("top_events", [])[:5]]
    return {"evidence": ev, "map_markers": markers, "cursor": state.get("cursor", 0) + 1}


@_timed("prediction")
def prediction_agent(state: AgentState) -> Dict[str, Any]:
    bb = _bb(state)
    zones = T.call(T.fire_risk_zones, top_k=8, **bb)
    anomalies = T.call(T.fire_anomalies, top_k=5, **bb)
    forecast = T.call(T.activity_forecast, top_k=5, **bb)
    classes = T.call(T.classify_hotspots, **bb)
    weather = None
    if zones.get("zones"):
        z = zones["zones"][0]
        weather = T.call(T.point_weather, latitude=z["latitude"], longitude=z["longitude"])
    markers = [{"lat": z["latitude"], "lon": z["longitude"], "label": f"{z['risk_level']} ({z['risk_index']})", "kind": "risk"}
               for z in zones.get("zones", [])[:5]]
    return {"evidence": {"risk_zones": zones, "anomalies": {k: anomalies.get(k) for k in ("status", "unit", "flagged", "anomalies", "frp_spike_threshold_mw")},
                         "forecast": forecast, "hotspot_classes": classes, "weather_top_zone": weather},
            "map_markers": markers, "cursor": state.get("cursor", 0) + 1}


@_timed("rl")
def rl_agent(state: AgentState) -> Dict[str, Any]:
    plan = T.call(T.response_plan, **_bb(state))
    return {"evidence": {"response_plan": plan}, "cursor": state.get("cursor", 0) + 1}


@_timed("research")
def research_agent(state: AgentState) -> Dict[str, Any]:
    res = T.call(T.search_nasa_docs, query=state["question"], top_k=4)
    cites = [{"title": c["title"], "source": c.get("source"), "section": c.get("section"),
              "relevance": c.get("relevance")} for c in res.get("citations", [])]
    return {"evidence": {"documents": res}, "citations": cites, "cursor": state.get("cursor", 0) + 1}


# ---------------------------------------------------------------------- #
# Report
# ---------------------------------------------------------------------- #
REPORT_PROMPT = """You are the Report Agent of EarthPulse, a NASA MODIS/VIIRS wildfire monitoring platform.
Write the answer to the user's question using ONLY the JSON evidence below.
Rules:
- Never invent numbers, places or datasets. If evidence is missing, say so.
- Distinguish satellite detection, harmonized fire event, risk index and prediction.
- The risk index describes observed activity; it is not a validated ignition probability.
- RL output is a simulated decision-support experiment, never an operational order.
- Answer in {language_name}. Use short headings and bullet points; cite document titles when used.
Question: {question}
Region: {region}
Evidence (JSON): {evidence}"""


def _fmt(n: Any) -> str:
    return f"{n:,}" if isinstance(n, int) else str(n)


def template_report(state: AgentState) -> str:
    ev = state.get("evidence", {})
    region = state.get("region_name") or "the loaded data (global)"
    lines = [f"**EarthPulse multi-agent report — {region}**", ""]
    s = ev.get("satellite_summary")
    if s:
        lines += ["**Satellite agent (MODIS + VIIRS)**",
                  f"- Source: `{s['source']}` · raw detections: {_fmt(s['raw_detections'])} "
                  f"({', '.join(f'{k}: {_fmt(v)}' for k, v in s['by_sensor_family'].items())})",
                  f"- Harmonized fire events: {_fmt(s['harmonized_events'])} — "
                  + ", ".join(f"{k}: {_fmt(v)}" for k, v in s["by_match_type"].items()),
                  f"- Total FRP {s['frp_total_mw']:,} MW · mean {s['frp_mean_mw']} MW · p95 {s['frp_p95_mw']} MW · night share {s['night_fraction']:.0%}"]
        if s.get("sampled") and s.get("feed_totals"):
            ft = s["feed_totals"]
            if state.get("language") in ("bn", "banglish"):
                lines.append(f"- দ্রষ্টব্য: মেমরি সীমিত হওয়ায় এই সার্ভার পুরো বিশ্বের {ft['total']:,}টি শনাক্তকরণের মধ্যে "
                             f"{ft['sampled_to']:,}টির নমুনা বিশ্লেষণ করে (সব MODIS, VIIRS-এর সমান-দূরত্বের নমুনা)। তাই উপরের "
                             f"VIIRS অংশ আসলের চেয়ে কম দেখায় (পুরো ফিড: MODIS {ft.get('MODIS', 0):,}, VIIRS {ft.get('VIIRS', 0):,})।")
            else:
                lines.append(f"- Note: this server analyses a sample of {ft['sampled_to']:,} of {ft['total']:,} global feed detections "
                             f"(all MODIS, an even VIIRS sample), so the VIIRS share above is lower than in the full feed "
                             f"(global feed: MODIS {ft.get('MODIS', 0):,}, VIIRS {ft.get('VIIRS', 0):,}).")
        if s.get("top_events"):
            t = s["top_events"][0]
            lines.append(f"- Strongest event: {t['harmonized_frp']} MW at {t['latitude']}, {t['longitude']} ({t['match_type']})")
        cal = ev.get("fire_calendar", {}).get("summary", {})
        if cal.get("peak_day"):
            lines.append(f"- Calendar: {cal['days']} day(s), peak {cal['peak_day']} with {_fmt(cal['peak_day_events'])} events")
        lines.append("")
    sc = ev.get("sensor_comparison")
    if sc:
        m = sc["matching"]
        lines += ["**MODIS vs VIIRS**"]
        for fam, d in sc["sensors"].items():
            lines.append(f"- {fam}: {_fmt(d['detections'])} detections, median FRP {d['frp_median_mw']} MW, night share {d['night_fraction']}")
        lines.append(f"- Co-observed match rate: MODIS {m.get('modis_match_rate_coobserved')}, VIIRS {m.get('viirs_match_rate_coobserved')}; "
                     f"mean distance {m.get('mean_match_distance_km')} km, mean time gap {m.get('mean_time_gap_min')} min")
        lines.append("")
    rz = ev.get("risk_zones")
    if rz and rz.get("zones"):
        lines += ["**Prediction agent — activity risk zones**"]
        for z in rz["zones"][:5]:
            lines.append(f"- {z['risk_level']} (index {z['risk_index']}): {z['latitude']}, {z['longitude']} — "
                         f"{z['events']} events, {z['frp_total_mw']:,} MW total")
        lines.append("  _Risk index = observed activity, not a validated ignition probability._")
    an = ev.get("anomalies")
    if an and an.get("anomalies"):
        a = an["anomalies"][0]
        lines.append(f"- Top anomaly ({an['unit']}): {a['date']} at {a['latitude']}, {a['longitude']} — "
                     f"{a['events']} events, {a['frp_total_mw']:,} MW; reasons: {', '.join(a['reasons'])}")
    fc = ev.get("forecast")
    if fc and fc.get("regions"):
        r = fc["regions"][0]
        lines.append(f"- 24h forecast ({r['method']}): busiest region near {r['latitude']}, {r['longitude']} — "
                     f"{r['forecast_next_24h']} events expected vs {r['last_24h_events']} in last 24h ({r['trend']})")
    hc = ev.get("hotspot_classes")
    if hc and hc.get("status") == "OK":
        lines.append(f"- Hotspot classes (Random Forest, weak labels): {hc['counts']}")
    w = ev.get("weather_top_zone")
    if w and w.get("temperature_c") is not None:
        lines.append(f"- NASA POWER weather at top zone ({w['date']}): {w['temperature_c']} °C, RH {w['relative_humidity_pct']}%, "
                     f"wind {w['wind_speed_ms']} m/s, rain {w['precipitation_mm']} mm")
    if rz or an or fc:
        lines.append("")
    rp = ev.get("response_plan")
    if rp and rp.get("status") == "OK":
        lines += [f"**RL decision agent — simulated allocation** (best policy: `{rp['best_policy']}`)"]
        for k, v in rp["policy_comparison"].items():
            lines.append(f"- {k}: return {v['return']}, damage {v['damage']}, mean response {v['response_time_h']} h")
        for step in rp["dispatch_plan"][:5]:
            lines.append(f"  - t+{step['t_h']}h team {step['team']} → {step['label']} "
                         f"({step.get('harmonized_frp')} MW, travel {step['travel_h']} h)")
        lines.append(f"  _{rp['disclaimer']}_")
        lines.append("")
    docs = ev.get("documents")
    if docs:
        lines += ["**Research agent — NASA documentation**"]
        if docs.get("answer"):
            lines.append(docs["answer"])
            for c in docs.get("citations", []):
                lines.append(f"  [{c['n']}] *{c['title']}* — {c['section']}")
        else:
            lines.append("- The knowledge base does not cover this question.")
        lines.append("")
    if state.get("errors"):
        lines.append("_Some agents reported errors: " + "; ".join(state["errors"]) + "_")
    lines.append("_No LLM configured: this report is assembled directly from tool outputs._")
    return "\n".join(lines)


# Bangla rendering of the evidence-only report (used when no LLM is configured).
# Ordered longest-first so longer phrases are replaced before their parts.
BN_REPORT = [
    ("_No LLM configured: this report is assembled directly from tool outputs._",
     "_কোনো LLM সংযুক্ত নেই: এই রিপোর্ট সরাসরি টুলের ফলাফল থেকে তৈরি।_"),
    ("_Risk index = observed activity, not a validated ignition probability._",
     "_ঝুঁকি সূচক = পর্যবেক্ষিত আগুনের তৎপরতা, নতুন আগুন লাগার যাচাইকৃত সম্ভাবনা নয়।_"),
    ("Simulated decision-support output. Not an operational dispatch order.",
     "সিমুলেটেড সিদ্ধান্ত-সহায়তা। এটি কোনো বাস্তব নির্দেশ নয়।"),
    ("**Prediction agent — activity risk zones**", "**প্রেডিকশন এজেন্ট — ঝুঁকিপূর্ণ এলাকা**"),
    ("**Satellite agent (MODIS + VIIRS)**", "**স্যাটেলাইট এজেন্ট (MODIS + VIIRS)**"),
    ("**RL decision agent — simulated allocation**", "**RL সিদ্ধান্ত এজেন্ট — সিমুলেটেড রিসোর্স বণ্টন**"),
    ("**Research agent — NASA documentation**", "**রিসার্চ এজেন্ট — NASA ডকুমেন্টেশন**"),
    ("The knowledge base does not cover this question.", "নলেজ বেসে এই প্রশ্নের তথ্য নেই।"),
    ("EarthPulse multi-agent report", "EarthPulse মাল্টি-এজেন্ট রিপোর্ট"),
    ("the loaded data (global)", "সারা বিশ্ব"),
    ("raw detections", "মূল শনাক্তকরণ"),
    ("Harmonized fire events", "সমন্বিত আগুনের ঘটনা"),
    ("Strongest event", "সবচেয়ে শক্তিশালী ঘটনা"),
    ("Total FRP", "মোট FRP"),
    ("night share", "রাতের অংশ"),
    ("Calendar:", "ক্যালেন্ডার:"),
    (" day(s), peak ", " দিন, সর্বোচ্চ "),
    (" with ", " — "),
    ("Co-observed match rate", "একসাথে দেখা পিক্সেলের মিলের হার"),
    ("mean distance", "গড় দূরত্ব"),
    ("mean time gap", "গড় সময়ের ব্যবধান"),
    ("detections", "শনাক্তকরণ"),
    ("median FRP", "মধ্যমা FRP"),
    ("Top anomaly", "প্রধান অস্বাভাবিকতা"),
    ("reasons:", "কারণ:"),
    ("24h forecast", "২৪ ঘণ্টার পূর্বাভাস"),
    ("busiest region near", "সবচেয়ে ব্যস্ত অঞ্চল"),
    ("events expected vs", "টি ঘটনা প্রত্যাশিত, তুলনায়"),
    ("in last 24h", "গত ২৪ ঘণ্টায়"),
    ("Hotspot classes (Random Forest, weak labels)", "হটস্পট শ্রেণি (Random Forest, দুর্বল লেবেল)"),
    ("NASA POWER weather at top zone", "শীর্ষ এলাকার NASA POWER আবহাওয়া"),
    ("best policy:", "সেরা নীতি:"),
    ("return", "রিটার্ন"),
    ("damage", "ক্ষতি"),
    ("mean response", "গড় সাড়া সময়"),
    ("events", "ঘটনা"),
    ("total", "মোট"),
    ("Very High", "অতি উচ্চ"),
    ("(index", "(সূচক"),
    ("travel", "যাত্রা"),
    ("team", "দল"),
    ("rising", "বাড়ছে"),
    ("falling", "কমছে"),
    ("stable", "স্থিতিশীল"),
    ("Some agents reported errors:", "কিছু এজেন্টে ত্রুটি:"),
    ("unusual feature combination", "অস্বাভাবিক বৈশিষ্ট্যের সমন্বয়"),
    ("High (", "উচ্চ ("), ("Medium (", "মাঝারি ("), ("Low (", "নিম্ন ("),
    (" · mean ", " · গড় "), (" at ", " অবস্থান "), ("wind ", "বাতাস "), ("rain ", "বৃষ্টি "),
    ("Source:", "উৎস:"),
    ("Printable report (Save as PDF)", "প্রিন্টযোগ্য রিপোর্ট (PDF হিসেবে সেভ করুন)"),
]


def to_bangla(text: str) -> str:
    # Protect identifiers (feature names, sources, H3 cells) from phrase replacement
    keep: List[str] = []

    def stash(m):
        keep.append(m.group(0))
        return f"\u0000{len(keep) - 1}\u0000"

    text = re.sub(r"`[^`]*`|\b\w+_\w+\b", stash, text)
    for en, bn in BN_REPORT:
        text = text.replace(en, bn)
    return re.sub(r"\u0000(\d+)\u0000", lambda m: keep[int(m.group(1))], text)


def _compact(ev: Dict[str, Any]) -> str:
    def trim(o, depth=0):
        if isinstance(o, list):
            return [trim(x, depth + 1) for x in o[:8]]
        if isinstance(o, dict):
            return {k: trim(v, depth + 1) for k, v in o.items() if k not in ("diurnal",)}
        if isinstance(o, str) and len(o) > 700:
            return o[:700] + "…"
        return o
    ev = dict(ev)
    if "fire_calendar" in ev:
        ev["fire_calendar"] = {"summary": ev["fire_calendar"]["summary"], "last_days": ev["fire_calendar"]["daily"][-10:]}
    return json.dumps(trim(ev), default=str)[:14000]


@_timed("report")
def report_agent(state: AgentState) -> Dict[str, Any]:
    ev = state.get("evidence", {})
    lang = state.get("language", "en")
    answer, used, errs = None, False, []
    llm = get_chat_model(state.get("model"))
    if llm is not None:
        try:
            msg = llm.invoke(REPORT_PROMPT.format(
                language_name="Bangla (বাংলা)" if lang in ("bn", "banglish") else "English",
                question=state["question"], region=state.get("region_name") or "global", evidence=_compact(ev)))
            answer, used = getattr(msg, "content", str(msg)), True
        except Exception as exc:
            errs.append(f"report LLM: {type(exc).__name__}")
    if not answer:
        answer = template_report(state)
        if lang in ("bn", "banglish"):
            answer = to_bangla(answer)

    action = None
    markers = state.get("map_markers", [])
    if state.get("bbox"):
        b = state["bbox"]
        lat, lon = (b["north"] + b["south"]) / 2, (b["east"] + b["west"]) / 2
        span_km = max(abs(b["north"] - b["south"]) * 111, 50)
        action = {"type": "fly_to_coords", "params": {"lat": lat, "lon": lon, "alt": int(min(8e6, span_km * 1800))}}
    elif markers:
        action = {"type": "fly_to_coords", "params": {"lat": markers[0]["lat"], "lon": markers[0]["lon"], "alt": 600000}}

    charts = []
    cal = ev.get("fire_calendar")
    if cal and cal.get("daily"):
        charts.append({"type": "bar", "title": "Harmonized fire events per day",
                       "x": [d["period"] for d in cal["daily"]],
                       "series": {"MODIS+VIIRS": [d["modis_viirs"] for d in cal["daily"]],
                                  "MODIS only": [d["modis_only"] for d in cal["daily"]],
                                  "VIIRS only": [d["viirs_only"] for d in cal["daily"]]}})
    rz = ev.get("risk_zones")
    if rz and rz.get("zones"):
        charts.append({"type": "bar", "title": "Top risk zones (activity index)",
                       "x": [f"{z['latitude']},{z['longitude']}" for z in rz["zones"][:8]],
                       "series": {"risk_index": [z["risk_index"] for z in rz["zones"][:8]]}})
    if re.search(r"report|pdf|download|রিপোর্ট", state["question"].lower()):
        from urllib.parse import quote
        region = state.get("region_name")
        url = "/api/reports/fire-summary?format=html" + (f"&region={quote(region)}" if region and region != "Current viewport" else "")
        label = "প্রিন্টযোগ্য রিপোর্ট (PDF হিসেবে সেভ করুন)" if lang in ("bn", "banglish") else "Printable report (Save as PDF)"
        answer += f"\n\n📄 {label}: [{url}]({url})"

    return {"answer": answer, "action": action, "charts": charts, "llm_used": used, "errors": errs}
