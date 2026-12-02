"""
Unified burning-activity calendar built from harmonized fire events.

Produces daily, monthly and diurnal (hour-of-day x date) summaries broken down by
match type (MODIS+VIIRS, MODIS_ONLY, VIIRS_ONLY), so the calendar stays consistent
when the sensor mix changes (e.g. the MODIS -> VIIRS transition).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

MATCH_TYPES = ("MODIS+VIIRS", "MODIS_ONLY", "VIIRS_ONLY", "OTHER")


def in_bbox(ev: Dict[str, Any], bbox: Optional[Dict[str, float]]) -> bool:
    """
    Rectangle test; when the region also names a country ("country" key), points
    inside the rectangle must additionally fall inside that country's border.
    """
    if not bbox:
        return True
    lat, lon = ev["latitude"], ev["longitude"]
    n, s, e, w = bbox.get("north", 90), bbox.get("south", -90), bbox.get("east", 180), bbox.get("west", -180)
    if not (s <= lat <= n):
        return False
    if not ((w <= lon <= e) if w <= e else (lon >= w or lon <= e)):
        return False
    country = bbox.get("country")
    if country:
        from ..core.countries import country_of
        found = country_of(lat, lon)
        if found is None:
            return False
        return found == country
    return True


def build_fire_calendar(events: List[Dict[str, Any]], bbox: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    daily: Dict[str, Dict[str, Any]] = {}
    monthly: Dict[str, Dict[str, Any]] = {}
    diurnal: Dict[str, List[int]] = defaultdict(lambda: [0] * 24)
    undated = 0

    for ev in events:
        if not in_bbox(ev, bbox):
            continue
        iso = ev.get("acq_datetime")
        if not iso:
            undated += 1
            continue
        dt = datetime.fromisoformat(iso)
        day, month = dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m")
        for key, store in ((day, daily), (month, monthly)):
            row = store.setdefault(key, {"events": 0, "frp_total": 0.0, "night": 0, **{t: 0 for t in MATCH_TYPES}})
            row["events"] += 1
            row[ev["match_type"]] += 1
            row["frp_total"] += ev.get("harmonized_frp") or 0.0
            row["night"] += 1 if ev.get("daynight") == "N" else 0
        diurnal[day][dt.hour] += 1

    def rows(store):
        out = []
        for k in sorted(store):
            r = store[k]
            out.append({
                "period": k,
                "events": r["events"],
                "modis_viirs": r["MODIS+VIIRS"],
                "modis_only": r["MODIS_ONLY"],
                "viirs_only": r["VIIRS_ONLY"],
                "other": r["OTHER"],
                "frp_total_mw": round(r["frp_total"], 1),
                "night_fraction": round(r["night"] / r["events"], 3) if r["events"] else 0.0,
            })
        return out

    daily_rows = rows(daily)
    peak = max(daily_rows, key=lambda r: r["events"]) if daily_rows else None
    return {
        "daily": daily_rows,
        "monthly": rows(monthly),
        "diurnal": [{"date": d, "hours": diurnal[d]} for d in sorted(diurnal)],
        "summary": {
            "days": len(daily_rows),
            "total_events": sum(r["events"] for r in daily_rows),
            "peak_day": peak["period"] if peak else None,
            "peak_day_events": peak["events"] if peak else 0,
            "undated_events": undated,
        },
    }
