"""
Model 04 - Fire activity anomaly detection (Isolation Forest).

Unit of analysis: an H3 resolution-4 cell (~1,770 km^2) on one UTC day, built from
harmonized events. Features describe intensity, density and composition, plus how
far the day departs from the same cell's own history when several days exist:

    log_events, log_frp_total, log_frp_max, frp_mean, night_fraction,
    viirs_only_fraction, events_zscore_vs_cell_history

Each flagged cell carries human-readable reasons (which features sit above the
99th percentile of the population). Point-level FRP spikes (> p99.9 of FRP across
all events) are reported separately.

Evaluation (no labelled anomalies exist in FIRMS): `injection_test` inserts
synthetic extreme cell-days and reports recall@K. This verifies the detector
responds to extreme activity; it is not a real-world precision estimate.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Tuple

import numpy as np

try:
    import h3
    HAS_H3 = True
except ImportError:  # pragma: no cover
    HAS_H3 = False

FEATURES = ["log_events", "log_frp_total", "log_frp_max", "frp_mean", "night_fraction",
            "viirs_only_fraction", "events_zscore_vs_history"]
CELL_RES = 4


def _cell(lat: float, lon: float) -> str:
    if HAS_H3:
        return h3.latlng_to_cell(lat, lon, CELL_RES)
    return f"{round(lat, 0)}:{round(lon, 0)}"


def _center(cell: str) -> Tuple[float, float]:
    if HAS_H3 and ":" not in cell:
        return h3.cell_to_latlng(cell)
    a, b = cell.split(":")
    return float(a), float(b)


def aggregate_cell_days(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    agg: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for e in events:
        day = (e.get("acq_datetime") or "")[:10] or "undated"
        key = (_cell(e["latitude"], e["longitude"]), day)
        a = agg.setdefault(key, {"n": 0, "frp": 0.0, "frp_max": 0.0, "night": 0, "viirs_only": 0})
        frp = e.get("harmonized_frp") or 0.0
        a["n"] += 1
        a["frp"] += frp
        a["frp_max"] = max(a["frp_max"], frp)
        a["night"] += e.get("daynight") == "N"
        a["viirs_only"] += e.get("match_type") == "VIIRS_ONLY"

    history: Dict[str, List[int]] = defaultdict(list)
    for (cell, _day), a in agg.items():
        history[cell].append(a["n"])

    rows = []
    for (cell, day), a in agg.items():
        h = history[cell]
        z = 0.0
        if len(h) >= 3:
            mu, sd = float(np.mean(h)), float(np.std(h))
            z = (a["n"] - mu) / sd if sd > 0 else 0.0
        rows.append({
            "cell": cell, "date": day, "events": a["n"], "frp_total": a["frp"], "frp_max": a["frp_max"],
            "x": [math.log1p(a["n"]), math.log1p(a["frp"]), math.log1p(a["frp_max"]),
                  a["frp"] / a["n"], a["night"] / a["n"], a["viirs_only"] / a["n"], z],
        })
    return rows


def detect_anomalies(events: List[Dict[str, Any]], top_k: int = 20, contamination: float = 0.01,
                     seed: int = 0) -> Dict[str, Any]:
    from sklearn.ensemble import IsolationForest

    rows = aggregate_cell_days(events)
    if len(rows) < 30:
        return {"status": "INSUFFICIENT_DATA", "detail": f"Need >= 30 cell-days, got {len(rows)}.",
                "anomalies": [], "frp_spikes": []}

    X = np.array([r["x"] for r in rows], dtype=float)
    forest = IsolationForest(n_estimators=200, contamination=contamination, random_state=seed).fit(X)
    scores = -forest.score_samples(X)  # higher = more anomalous
    flags = forest.predict(X) == -1
    p99 = np.percentile(X, 99, axis=0)

    order = np.argsort(-scores)
    anomalies = []
    for i in order[:top_k]:
        r = rows[i]
        reasons = [FEATURES[j] for j in range(len(FEATURES)) if X[i, j] >= p99[j] and X[i, j] > 0]
        lat, lon = _center(r["cell"])
        anomalies.append({
            "cell": r["cell"], "date": r["date"], "latitude": round(lat, 3), "longitude": round(lon, 3),
            "events": r["events"], "frp_total_mw": round(r["frp_total"], 1), "frp_max_mw": round(r["frp_max"], 1),
            "anomaly_score": round(float(scores[i]), 4), "flagged": bool(flags[i]),
            "reasons": reasons or ["unusual feature combination"],
        })

    frps = np.array([e.get("harmonized_frp") or 0.0 for e in events])
    thr = float(np.percentile(frps, 99.9)) if len(frps) else 0.0
    spikes = sorted((e for e in events if (e.get("harmonized_frp") or 0) > thr),
                    key=lambda e: -(e.get("harmonized_frp") or 0))[:top_k]
    return {
        "status": "OK",
        "unit": f"H3 res-{CELL_RES} cell x UTC day",
        "cell_days": len(rows),
        "flagged": int(flags.sum()),
        "anomalies": anomalies,
        "frp_spike_threshold_mw": round(thr, 1),
        "frp_spikes": [{
            "harmonized_id": e.get("harmonized_id"), "latitude": e["latitude"], "longitude": e["longitude"],
            "harmonized_frp": e.get("harmonized_frp"), "match_type": e.get("match_type"),
            "acq_datetime": e.get("acq_datetime"),
        } for e in spikes],
    }


def injection_test(events: List[Dict[str, Any]], n_inject: int = 10, seed: int = 3) -> Dict[str, Any]:
    """Recall@K for synthetic extreme cell-days injected into the real data."""
    rng = random.Random(seed)
    base = [e for e in events if e.get("acq_datetime")]
    if len(base) < 100:
        return {"status": "INSUFFICIENT_DATA"}
    injected = []
    day = base[0]["acq_datetime"][:10]
    for k in range(n_inject):
        lat, lon = rng.uniform(-50, 60), rng.uniform(-170, 170)
        cell = _cell(lat, lon)
        injected.append(cell)
        for _ in range(rng.randint(150, 400)):
            injected_ev = {"latitude": lat + rng.uniform(-0.05, 0.05), "longitude": lon + rng.uniform(-0.05, 0.05),
                           "harmonized_frp": rng.uniform(200, 900), "daynight": "N",
                           "match_type": "MODIS+VIIRS", "acq_datetime": f"{day}T13:00:00+00:00"}
            base.append(injected_ev)
    res = detect_anomalies(base, top_k=n_inject * 2)
    found = {a["cell"] for a in res["anomalies"]}
    hits = sum(1 for c in injected if c in found)
    return {"status": "OK", "injected": n_inject, "k": n_inject * 2, "recall_at_k": round(hits / n_inject, 3)}
