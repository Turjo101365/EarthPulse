"""
Threshold-based intelligent alert system.

Rules (all thresholds overridable through environment variables):
  FRP_SPIKE       harmonized event FRP >= ALERT_FRP_WARN_MW (500) / ALERT_FRP_CRIT_MW (1000)
  ANOMALY         Isolation Forest flagged cell-day on the most recent date
  NEW_CLUSTER     H3 res-4 cell with >= ALERT_NEW_CLUSTER_MIN (10) events on the latest day
                  and none on earlier days in the record
  VERY_HIGH_RISK  activity risk zones ranked Very High
  RISING_TREND    regions whose 24 h forecast exceeds the last 24 h by > 50 %
  DATA_FRESHNESS  newest acquisition older than 6 h (warning) / 24 h (critical)

Alerts are generated on demand from the cached harmonized events. They are
monitoring signals for analysts, not emergency warnings.
"""

from __future__ import annotations

import hashlib
import os
import time
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..analytics.service import intelligence_service as intel

try:
    import h3
    HAS_H3 = True
except ImportError:  # pragma: no cover
    HAS_H3 = False

SEVERITY_RANK = {"critical": 0, "warning": 1, "info": 2}


def _env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _alert(kind: str, severity: str, title: str, message: str, lat=None, lon=None, **evidence) -> Dict[str, Any]:
    ident = hashlib.sha1(f"{kind}|{title}|{lat}|{lon}".encode()).hexdigest()[:12]
    return {"id": f"ALR-{ident}", "type": kind, "severity": severity, "title": title, "message": message,
            "latitude": lat, "longitude": lon, "evidence": evidence,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}


class AlertEngine:
    def evaluate(self, bbox: Optional[Dict[str, float]] = None, include_forecast: bool = True) -> Dict[str, Any]:
        h = intel.harmonize()
        events = intel.events(bbox=bbox)
        alerts: List[Dict[str, Any]] = []
        if not events:
            return {"status": "NO_DATA", "alerts": [], "counts": {}}

        warn, crit = _env("ALERT_FRP_WARN_MW", 500), _env("ALERT_FRP_CRIT_MW", 1000)
        for e in sorted(events, key=lambda e: -e["harmonized_frp"])[:25]:
            if e["harmonized_frp"] < warn:
                break
            sev = "critical" if e["harmonized_frp"] >= crit else "warning"
            alerts.append(_alert("FRP_SPIKE", sev, f"FRP spike {e['harmonized_frp']:,.0f} MW",
                                 f"{e['match_type']} event at {e['latitude']}, {e['longitude']} ({e['acq_datetime']}).",
                                 e["latitude"], e["longitude"], harmonized_id=e.get("harmonized_id"),
                                 satellites=e.get("satellites")))

        dated = [e for e in events if e.get("acq_datetime")]
        if dated:
            latest_day = max(e["acq_datetime"][:10] for e in dated)
            # anomalies on the latest day
            from ..ml.anomaly_detector import detect_anomalies
            an = detect_anomalies(events, top_k=30)
            for a in [a for a in an.get("anomalies", []) if a["flagged"] and a["date"] == latest_day][:5]:
                alerts.append(_alert("ANOMALY", "warning", f"Unusual fire activity ({a['events']} events)",
                                     f"Isolation Forest flagged {a['date']}: {a['frp_total_mw']:,} MW total; "
                                     f"reasons: {', '.join(a['reasons'])}.", a["latitude"], a["longitude"],
                                     cell=a["cell"], anomaly_score=a["anomaly_score"]))
            # new clusters
            if HAS_H3:
                min_new = int(_env("ALERT_NEW_CLUSTER_MIN", 10))
                cell_days: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
                for e in dated:
                    cell_days[h3.latlng_to_cell(e["latitude"], e["longitude"], 4)][e["acq_datetime"][:10]] += 1
                days = sorted({e["acq_datetime"][:10] for e in dated})
                if len(days) >= 2:
                    new = [(c, d[latest_day]) for c, d in cell_days.items()
                           if d.get(latest_day, 0) >= min_new and sum(v for k, v in d.items() if k != latest_day) == 0]
                    for c, n in sorted(new, key=lambda x: -x[1])[:5]:
                        lat, lon = h3.cell_to_latlng(c)
                        alerts.append(_alert("NEW_CLUSTER", "warning", f"New fire cluster ({n} events)",
                                             f"Cell {c} had no detections earlier in the record and {n} on {latest_day}.",
                                             round(lat, 3), round(lon, 3), cell=c))
            # freshness
            newest = max(datetime.fromisoformat(e["acq_datetime"]) for e in dated)
            age_h = (datetime.now(timezone.utc) - newest).total_seconds() / 3600
            if age_h > 6:
                alerts.append(_alert("DATA_FRESHNESS", "critical" if age_h > 24 else "warning",
                                     f"Data is {age_h:.1f} h old",
                                     f"Newest acquisition {newest.isoformat()}. Refresh the FIRMS NRT feed.",
                                     age_hours=round(age_h, 1), source=h["source"]))

        rz = intel.risk_zones(bbox=bbox, top_k=5)
        for z in [z for z in rz.get("zones", []) if z["risk_level"] == "Very High"][:5]:
            alerts.append(_alert("VERY_HIGH_RISK", "info", f"Very High activity zone (index {z['risk_index']})",
                                 f"{z['events']} events, {z['frp_total_mw']:,} MW total, max {z['frp_max_mw']} MW.",
                                 z["latitude"], z["longitude"], cell=z["cell"]))

        if include_forecast:
            from ..ml.activity_forecaster import activity_forecaster
            fc = activity_forecaster.forecast(events, top_k=50)
            for r in fc.get("regions", []):
                if r["last_24h_events"] >= 20 and r["forecast_next_24h"] > 1.5 * r["last_24h_events"]:
                    alerts.append(_alert("RISING_TREND", "warning", f"Rising activity forecast (+{(r['forecast_next_24h'] / r['last_24h_events'] - 1):.0%})",
                                         f"{r['method']} forecasts {r['forecast_next_24h']} events next 24 h vs {r['last_24h_events']}.",
                                         r["latitude"], r["longitude"], region=r["region"]))

        alerts.sort(key=lambda a: (SEVERITY_RANK[a["severity"]], a["type"]))
        counts: Dict[str, int] = defaultdict(int)
        for a in alerts:
            counts[a["severity"]] += 1
        return {"status": "OK", "source": h["source"], "alerts": alerts, "counts": dict(counts),
                "note": "Monitoring signals derived from satellite detections; not official emergency warnings."}


alert_engine = AlertEngine()
