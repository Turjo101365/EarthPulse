"""
Fire activity report generator.

Formats:
  json      structured sections
  markdown  plain Markdown
  html      self-contained printable page (browser "Print -> Save as PDF")
"""

from __future__ import annotations

import html
import time
from typing import Any, Dict, List, Optional

from ..analytics.service import intelligence_service as intel


def _table(headers: List[str], rows: List[List[Any]]) -> Dict[str, Any]:
    return {"headers": headers, "rows": rows}


def build_sections(region_name: Optional[str], bbox: Optional[Dict[str, float]], include_rl: bool = True) -> Dict[str, Any]:
    from ..alerts.engine import alert_engine
    from ..ml.activity_forecaster import activity_forecaster
    from ..ml.anomaly_detector import detect_anomalies

    s = intel.summary(bbox=bbox)
    cal = intel.calendar(bbox=bbox)
    cmp = intel.sensor_comparison(bbox=bbox)
    rz = intel.risk_zones(bbox=bbox, top_k=10)
    events = intel.events(bbox=bbox)
    an = detect_anomalies(events, top_k=8) if events else {"anomalies": []}
    fc = activity_forecaster.forecast(events, top_k=8) if events else {"regions": []}
    alerts = alert_engine.evaluate(bbox=bbox, include_forecast=False)

    sections: List[Dict[str, Any]] = [
        {"title": "Overview", "bullets": [
            f"Data source: {s['source']} ({s['window']} window)",
            f"Raw detections: {s['raw_detections']:,} — " + ", ".join(f"{k} {v:,}" for k, v in s["by_sensor_family"].items()),
            f"Harmonized fire events: {s['harmonized_events']:,} — " + ", ".join(f"{k} {v:,}" for k, v in s["by_match_type"].items()),
            f"Total FRP {s['frp_total_mw']:,} MW; mean {s['frp_mean_mw']} MW; 95th percentile {s['frp_p95_mw']} MW",
            f"Night-time share of events: {s['night_fraction']:.0%}",
        ]},
        {"title": "Fire activity calendar (daily)", "table": _table(
            ["Date", "Events", "MODIS+VIIRS", "MODIS only", "VIIRS only", "FRP total (MW)", "Night share"],
            [[d["period"], d["events"], d["modis_viirs"], d["modis_only"], d["viirs_only"], d["frp_total_mw"], d["night_fraction"]]
             for d in cal["daily"]])},
        {"title": "MODIS vs VIIRS", "table": _table(
            ["Sensor", "Detections", "Median FRP (MW)", "Mean FRP (MW)", "Night share", "Satellites"],
            [[fam, d["detections"], d["frp_median_mw"], d["frp_mean_mw"], d["night_fraction"],
              ", ".join(f"{k} {v}" for k, v in d["satellites"].items())] for fam, d in cmp["sensors"].items()]),
         "bullets": [
             f"Co-observed MODIS match rate: {cmp['matching'].get('modis_match_rate_coobserved')}; "
             f"VIIRS: {cmp['matching'].get('viirs_match_rate_coobserved')}",
             f"Mean match distance {cmp['matching'].get('mean_match_distance_km')} km; mean time gap {cmp['matching'].get('mean_time_gap_min')} min",
             f"FRP calibration: {cmp['matching'].get('frp_calibration')}",
         ]},
        {"title": "Activity risk zones", "table": _table(
            ["Level", "Index", "Lat", "Lon", "Events", "FRP total (MW)", "Max FRP (MW)"],
            [[z["risk_level"], z["risk_index"], z["latitude"], z["longitude"], z["events"], z["frp_total_mw"], z["frp_max_mw"]]
             for z in rz.get("zones", [])]),
         "bullets": ["Risk index describes observed activity; it is not a validated ignition probability."]},
        {"title": "Anomalies (Isolation Forest)", "table": _table(
            ["Date", "Lat", "Lon", "Events", "FRP total (MW)", "Score", "Reasons"],
            [[a["date"], a["latitude"], a["longitude"], a["events"], a["frp_total_mw"], a["anomaly_score"], ", ".join(a["reasons"])]
             for a in an.get("anomalies", [])])},
        {"title": "Next 24 h activity forecast", "table": _table(
            ["Lat", "Lon", "Last 24 h", "Forecast 24 h", "Trend", "Method"],
            [[r["latitude"], r["longitude"], r["last_24h_events"], r["forecast_next_24h"], r["trend"], r["method"]]
             for r in fc.get("regions", [])])},
        {"title": "Alerts", "table": _table(
            ["Severity", "Type", "Title", "Message"],
            [[a["severity"], a["type"], a["title"], a["message"]] for a in alerts.get("alerts", [])[:20]])},
    ]
    if include_rl and events:
        from ..rl.engine import rl_engine
        rp = rl_engine.recommend(events)
        sections.append({"title": "Simulated emergency-response allocation (RL)", "table": _table(
            ["Policy", "Return", "Damage", "Mean response (h)", "Cost"],
            [[k, v["return"], v["damage"], v["response_time_h"], v["cost"]] for k, v in rp["policy_comparison"].items()]),
            "bullets": [f"Best policy on this scenario: {rp['best_policy']}", rp["disclaimer"]]})
    sections.append({"title": "Limitations", "bullets": [
        "FIRMS NRT detections are replaced by science-quality products after ~2-5 months; use standard products for research.",
        "A hotspot is a thermal detection, not a confirmed fire; MODIS/VIIRS footprints differ (1 km vs 375 m).",
        "Region filters are bounding boxes, so neighbouring countries can be included.",
        "Hotspot classes use weak labels; the RL environment is a simplified simulation; exposure is simulated.",
    ]})
    return {
        "title": f"EarthPulse Fire Activity Report — {region_name or 'Global'}",
        "generated_at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "region": region_name or "Global", "bbox": bbox, "sections": sections,
    }


def to_markdown(rep: Dict[str, Any]) -> str:
    out = [f"# {rep['title']}", f"_Generated {rep['generated_at']}_", ""]
    for sec in rep["sections"]:
        out.append(f"## {sec['title']}")
        if "table" in sec:
            t = sec["table"]
            if t["rows"]:
                out.append("| " + " | ".join(t["headers"]) + " |")
                out.append("|" + "---|" * len(t["headers"]))
                for r in t["rows"]:
                    out.append("| " + " | ".join(str(c) for c in r) + " |")
            else:
                out.append("_No rows._")
            out.append("")
        for b in sec.get("bullets", []):
            out.append(f"- {b}")
        out.append("")
    return "\n".join(out)


def to_html(rep: Dict[str, Any]) -> str:
    e = html.escape
    body = []
    for sec in rep["sections"]:
        body.append(f"<section><h2>{e(sec['title'])}</h2>")
        if "table" in sec:
            t = sec["table"]
            if t["rows"]:
                body.append("<table><thead><tr>" + "".join(f"<th>{e(h)}</th>" for h in t["headers"]) + "</tr></thead><tbody>")
                for r in t["rows"]:
                    body.append("<tr>" + "".join(f"<td>{e(str(c))}</td>" for c in r) + "</tr>")
                body.append("</tbody></table>")
            else:
                body.append("<p class='muted'>No rows.</p>")
        if sec.get("bullets"):
            body.append("<ul>" + "".join(f"<li>{e(str(b))}</li>" for b in sec["bullets"]) + "</ul>")
        body.append("</section>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(rep['title'])}</title>
<style>
:root{{--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--accent:#ea580c}}
body{{font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);max-width:1000px;margin:24px auto;padding:0 16px;background:#fff}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:16px;border-bottom:2px solid var(--accent);padding-bottom:4px;margin-top:28px}}
table{{border-collapse:collapse;width:100%;font-size:12.5px;display:block;overflow-x:auto}}
th,td{{border:1px solid var(--line);padding:4px 8px;text-align:left;white-space:nowrap}} th{{background:#f8fafc}}
.muted{{color:var(--muted)}} .bar{{display:flex;gap:8px;margin:12px 0}}
button{{padding:6px 12px;border:1px solid var(--line);border-radius:6px;background:#fff;cursor:pointer}}
@media print{{.bar{{display:none}} body{{margin:0}}}}
</style></head><body>
<h1>{e(rep['title'])}</h1><div class="muted">Generated {e(rep['generated_at'])} · NASA FIRMS MODIS + VIIRS · EarthPulse</div>
<div class="bar"><button onclick="window.print()">Print / Save as PDF</button></div>
{''.join(body)}
</body></html>"""


def build_fire_report(region_name: Optional[str], bbox: Optional[Dict[str, float]], fmt: str = "html",
                      include_rl: bool = True):
    rep = build_sections(region_name, bbox, include_rl=include_rl)
    if fmt == "json":
        return rep
    if fmt in ("md", "markdown"):
        return to_markdown(rep)
    return to_html(rep)
