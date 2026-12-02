"""
Fire intelligence service: one cached entry point for harmonized events and every
analytic built on them (calendar, sensor comparison, regional risk ranking, ML
models, alerts). The FastAPI routes, the LangGraph agents and the report builder
all call this service so they report the same numbers.
"""

from __future__ import annotations

import math
import os
import threading
import time
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..core.hotspot_store import get_working_detections
from ..harmonizer.fire_calendar import build_fire_calendar, in_bbox
from ..harmonizer.matching import ModisViirsMatcher, evaluate_matcher

try:
    import h3
    HAS_H3 = True
except ImportError:  # pragma: no cover
    HAS_H3 = False

# Named regions -> bounding boxes (north, south, east, west). Used by the agents to
# turn "fires in Brazil" into a spatial filter without a geocoder round-trip.
REGION_BBOXES: Dict[str, Dict[str, float]] = {
    "brazil": {"north": 5.3, "south": -33.8, "east": -34.8, "west": -74.0, "country": "Brazil"},
    "amazon": {"north": 5.0, "south": -17.0, "east": -44.0, "west": -79.0},
    "pantanal": {"north": -15.5, "south": -22.5, "east": -54.5, "west": -59.5},
    "california": {"north": 42.0, "south": 32.5, "east": -114.1, "west": -124.5},
    "united states": {"north": 49.4, "south": 24.5, "east": -66.9, "west": -124.8, "country": "United States of America"},
    "usa": {"north": 49.4, "south": 24.5, "east": -66.9, "west": -124.8, "country": "United States of America"},
    "canada": {"north": 70.0, "south": 41.7, "east": -52.6, "west": -141.0, "country": "Canada"},
    "mexico": {"north": 32.7, "south": 14.5, "east": -86.7, "west": -118.4, "country": "Mexico"},
    "australia": {"north": -10.0, "south": -43.7, "east": 153.7, "west": 113.0, "country": "Australia"},
    "indonesia": {"north": 6.0, "south": -11.0, "east": 141.0, "west": 95.0, "country": "Indonesia"},
    "india": {"north": 35.5, "south": 6.7, "east": 97.4, "west": 68.1, "country": "India"},
    "bangladesh": {"north": 26.7, "south": 20.6, "east": 92.7, "west": 88.0, "country": "Bangladesh"},
    "sundarbans": {"north": 22.6, "south": 21.5, "east": 89.9, "west": 88.8},
    "chittagong": {"north": 23.0, "south": 21.0, "east": 92.7, "west": 91.4},
    "china": {"north": 53.6, "south": 18.2, "east": 134.8, "west": 73.5, "country": "China"},
    "russia": {"north": 77.7, "south": 41.2, "east": 180.0, "west": 27.0, "country": "Russia"},
    "siberia": {"north": 75.0, "south": 48.0, "east": 180.0, "west": 60.0},
    "africa": {"north": 37.3, "south": -34.8, "east": 51.4, "west": -17.6},
    "congo": {"north": 5.4, "south": -13.5, "east": 31.3, "west": 12.2},
    "europe": {"north": 71.0, "south": 34.5, "east": 40.0, "west": -25.0},
    "greece": {"north": 41.8, "south": 34.8, "east": 28.3, "west": 19.4, "country": "Greece"},
    "spain": {"north": 43.8, "south": 36.0, "east": 3.3, "west": -9.3, "country": "Spain"},
    "south america": {"north": 12.5, "south": -55.9, "east": -34.8, "west": -81.4},
    "southeast asia": {"north": 28.5, "south": -11.0, "east": 141.0, "west": 92.0},
    "argentina": {"north": -21.8, "south": -55.1, "east": -53.6, "west": -73.6, "country": "Argentina"},
    "thailand": {"north": 20.5, "south": 5.6, "east": 105.7, "west": 97.3, "country": "Thailand"},
    "myanmar": {"north": 28.6, "south": 9.6, "east": 101.2, "west": 92.2, "country": "Myanmar"},
    "nigeria": {"north": 13.9, "south": 4.2, "east": 14.7, "west": 2.7, "country": "Nigeria"},
}


# Bangla names (and common Banglish spellings) -> region keys
REGION_ALIASES: Dict[str, str] = {
    "বাংলাদেশ": "bangladesh", "ভারত": "india", "ব্রাজিল": "brazil", "আমাজন": "amazon",
    "অস্ট্রেলিয়া": "australia", "অস্ট্রেলিয়া": "australia", "সুন্দরবন": "sundarbans", "চট্টগ্রাম": "chittagong",
    "আফ্রিকা": "africa", "ক্যালিফোর্নিয়া": "california", "কানাডা": "canada", "ইন্দোনেশিয়া": "indonesia",
    "চীন": "china", "রাশিয়া": "russia", "ইউরোপ": "europe", "মিয়ানমার": "myanmar", "থাইল্যান্ড": "thailand",
    "amrika": "united states", "bharot": "india", "brazil e": "brazil",
}


def resolve_region(text: str) -> Tuple[Optional[str], Optional[Dict[str, float]]]:
    """Finds a known region name (English, Bangla or Banglish) inside free text."""
    t = (text or "").lower()
    for alias in sorted(REGION_ALIASES, key=len, reverse=True):
        if alias in t:
            key = REGION_ALIASES[alias]
            return key.title(), REGION_BBOXES[key]
    for name in sorted(REGION_BBOXES, key=len, reverse=True):
        if name in t:
            return name.title(), REGION_BBOXES[name]
    return None, None


def bbox_around(lat: float, lon: float, half_km: float) -> Dict[str, float]:
    dlat = half_km / 111.32
    dlon = half_km / (111.32 * max(0.1, math.cos(math.radians(lat))))
    return {"north": min(90, lat + dlat), "south": max(-90, lat - dlat),
            "east": min(180, lon + dlon), "west": max(-180, lon - dlon)}


class IntelligenceService:
    def __init__(self):
        self._lock = threading.Lock()
        self._cache: Dict[Tuple, Dict[str, Any]] = {}

    # ------------------------------------------------------------------ #
    def harmonize(self, window: str = "24h", download: Optional[bool] = None, time_window_min: float = 120.0,
                  refresh: bool = False, prefer: str = "auto") -> Dict[str, Any]:
        if download is None:
            # Agents and reports call without arguments: fetch FIRMS if the cache is
            # missing or stale (downloads only happen when files are > 3 h old).
            download = os.getenv("FIRMS_AUTO_DOWNLOAD", "true").lower() in ("1", "true", "yes")
        dets, source = get_working_detections(prefer=prefer, window=window, download=download)
        key = (source, window, len(dets), time_window_min)
        with self._lock:
            if not refresh and key in self._cache:
                return self._cache[key]
        t0 = time.time()
        res = ModisViirsMatcher(time_window_min=time_window_min).match(dets) if dets else \
            {"events": [], "metrics": {}, "calibration": None}
        entry = {
            "source": source,
            "window": window,
            "detections": dets,
            "events": res["events"],
            "metrics": res["metrics"],
            "computed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "compute_seconds": round(time.time() - t0, 2),
        }
        with self._lock:
            # keep only the latest entry per window to bound memory
            for k in [k for k in self._cache if k[1] == window]:
                del self._cache[k]
            self._cache[key] = entry
        return entry

    def status(self) -> Dict[str, Any]:
        return {
            "cached": [{"source": k[0], "window": k[1], "detections": k[2], "time_window_min": k[3],
                        "events": len(v["events"]), "computed_at": v["computed_at"]}
                       for k, v in self._cache.items()]
        }

    # ------------------------------------------------------------------ #
    def events(self, bbox: Optional[Dict[str, float]] = None, **kw) -> List[Dict[str, Any]]:
        evs = self.harmonize(**kw)["events"]
        return [e for e in evs if in_bbox(e, bbox)] if bbox else evs

    def calendar(self, bbox=None, **kw) -> Dict[str, Any]:
        h = self.harmonize(**kw)
        cal = build_fire_calendar(h["events"], bbox)
        cal["source"] = h["source"]
        return cal

    def matcher_evaluation(self, **kw) -> Dict[str, Any]:
        h = self.harmonize(**kw)
        return {"real_data_metrics": h["metrics"], "controlled_benchmark": evaluate_matcher(h["detections"])}

    def summary(self, bbox=None, **kw) -> Dict[str, Any]:
        h = self.harmonize(**kw)
        dets = [d for d in h["detections"] if in_bbox(d, bbox)] if bbox else h["detections"]
        evs = [e for e in h["events"] if in_bbox(e, bbox)] if bbox else h["events"]
        frp = np.array([e["harmonized_frp"] for e in evs]) if evs else np.zeros(0)
        by_sat = Counter(d.get("satellite") for d in dets)
        by_fam = Counter(d.get("sensor_family") for d in dets)
        by_type = Counter(e["match_type"] for e in evs)
        top = sorted(evs, key=lambda e: -e["harmonized_frp"])[:10]
        from ..core.hotspot_store import FEED_TOTALS
        feed = FEED_TOTALS.get(h["window"]) if h["source"].startswith("nasa_firms") else None
        sampled = bool(feed and feed.get("sampled_to", 0) < feed.get("total", 0))
        return {
            "source": h["source"],
            "window": h["window"],
            "sampled": sampled,
            "feed_totals": feed if sampled else None,
            "raw_detections": len(dets),
            "harmonized_events": len(evs),
            "by_sensor_family": dict(by_fam),
            "by_satellite": dict(by_sat),
            "by_match_type": dict(by_type),
            "frp_total_mw": round(float(frp.sum()), 1),
            "frp_mean_mw": round(float(frp.mean()), 2) if len(frp) else 0.0,
            "frp_p95_mw": round(float(np.percentile(frp, 95)), 1) if len(frp) else 0.0,
            "night_fraction": round(sum(e["daynight"] == "N" for e in evs) / len(evs), 3) if evs else 0.0,
            "top_events": [{k: e[k] for k in ("harmonized_id", "latitude", "longitude", "harmonized_frp",
                                                "match_type", "acq_datetime", "satellites")} for e in top],
        }

    def sensor_comparison(self, bbox=None, **kw) -> Dict[str, Any]:
        h = self.harmonize(**kw)
        dets = [d for d in h["detections"] if in_bbox(d, bbox)] if bbox else h["detections"]
        bins = [0, 5, 10, 25, 50, 100, 250, 500, 1e9]
        labels = ["<5", "5-10", "10-25", "25-50", "50-100", "100-250", "250-500", "500+"]
        out = {}
        for fam in ("MODIS", "VIIRS"):
            sub = [d for d in dets if d["sensor_family"] == fam]
            frp = np.array([d["frp"] for d in sub]) if sub else np.zeros(0)
            hist = np.histogram(frp, bins=bins)[0].tolist() if len(frp) else [0] * len(labels)
            out[fam] = {
                "detections": len(sub),
                "satellites": dict(Counter(d["satellite"] for d in sub)),
                "frp_median_mw": round(float(np.median(frp)), 2) if len(frp) else None,
                "frp_mean_mw": round(float(frp.mean()), 2) if len(frp) else None,
                "night_fraction": round(sum(d["daynight"] == "N" for d in sub) / len(sub), 3) if sub else None,
                "frp_histogram": dict(zip(labels, hist)),
            }
        return {"source": h["source"], "sensors": out, "matching": h["metrics"]}

    def risk_zones(self, bbox=None, top_k: int = 15, h3_res: int = 3, **kw) -> Dict[str, Any]:
        """
        Activity-based risk index per H3 cell: combines event count, total FRP, max FRP
        and night-time persistence, ranked into Low / Medium / High / Very High by
        quantile. It describes CURRENT observed activity; it is not a validated
        probability of future ignition.
        """
        evs = self.events(bbox=bbox, **kw)
        cells: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"n": 0, "frp": 0.0, "max": 0.0, "night": 0,
                                                                  "lat": 0.0, "lon": 0.0})
        for e in evs:
            c = h3.latlng_to_cell(e["latitude"], e["longitude"], h3_res) if HAS_H3 else \
                f"{round(e['latitude'])}:{round(e['longitude'])}"
            a = cells[c]
            a["n"] += 1
            a["frp"] += e["harmonized_frp"]
            a["max"] = max(a["max"], e["harmonized_frp"])
            a["night"] += e["daynight"] == "N"
            a["lat"] += e["latitude"]
            a["lon"] += e["longitude"]
        if not cells:
            return {"status": "NO_DATA", "zones": []}
        keys = list(cells)
        n = np.log1p([cells[k]["n"] for k in keys])
        f = np.log1p([cells[k]["frp"] for k in keys])
        m = np.log1p([cells[k]["max"] for k in keys])
        night = np.array([cells[k]["night"] / cells[k]["n"] for k in keys])

        def norm(x):
            return (x - x.min()) / (x.max() - x.min()) if x.max() > x.min() else np.zeros_like(x)

        score = 100 * (0.35 * norm(n) + 0.35 * norm(f) + 0.2 * norm(m) + 0.1 * night)
        q50, q80, q95 = np.percentile(score, [50, 80, 95])
        order = np.argsort(-score)
        zones = []
        for i in order[:top_k]:
            k, a = keys[i], cells[keys[i]]
            s = float(score[i])
            level = "Very High" if s >= q95 else "High" if s >= q80 else "Medium" if s >= q50 else "Low"
            zones.append({
                "cell": k, "latitude": round(a["lat"] / a["n"], 3), "longitude": round(a["lon"] / a["n"], 3),
                "events": a["n"], "frp_total_mw": round(a["frp"], 1), "frp_max_mw": round(a["max"], 1),
                "night_fraction": round(a["night"] / a["n"], 2), "risk_index": round(s, 1), "risk_level": level,
            })
        return {
            "status": "OK",
            "method": "activity-based risk index (observed activity, not a validated ignition probability)",
            "h3_resolution": h3_res, "cells_ranked": len(keys), "zones": zones,
        }


intelligence_service = IntelligenceService()
