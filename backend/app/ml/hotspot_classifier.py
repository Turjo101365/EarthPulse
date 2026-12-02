"""
Model 02 - Hotspot classification with a Random Forest.

Classes
  0 vegetation_fire           - nominal/high confidence, not a persistent source
  1 possible_false_detection  - low-confidence detection
  2 other_thermal_anomaly     - persistent static source: the same ~1 km cell is detected
                                on >= 70% of the days in the record (and >= 3 days).
                                Gas flares, volcanoes and industry burn continuously;
                                vegetation fires move on, even multi-day deforestation fires.

Labels are WEAK labels derived from FIRMS confidence and multi-day persistence
(FIRMS NRT feeds carry no ground-truth "type" field). Neither confidence nor the
persistence count is used as a model input, so the forest has to learn the classes
from radiometry (brightness, background temperature, FRP), pixel geometry,
day/night, sensor and local detection density. That makes it useful for records
that lack a confidence value and gives explainable feature importances, but its
scores measure agreement with the weak labels, not field-verified accuracy.

Evaluation uses a spatial block hold-out (2-degree blocks) to limit leakage from
spatial autocorrelation.
"""

from __future__ import annotations

import json
import math
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..core.hotspot_store import detection_datetime

ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "rf_hotspot_classifier.joblib"
META_PATH = ARTIFACT_DIR / "rf_hotspot_classifier.json"

CLASSES = ["vegetation_fire", "possible_false_detection", "other_thermal_anomaly"]
FEATURES = [
    "brightness_k", "background_k", "temp_diff_k", "log_frp", "pixel_area_km2",
    "is_night", "is_viirs", "abs_lat", "local_solar_hour_sin", "local_solar_hour_cos",
    "neighbors_same_day_5km",
]


def _cell(lat: float, lon: float, size: float = 0.01) -> Tuple[int, int]:
    return int(math.floor(lat / size)), int(math.floor(lon / size))


def build_context(dets: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pre-computes persistence (distinct days per ~1 km cell) and same-day density."""
    days_per_cell: Dict[Tuple[int, int], set] = defaultdict(set)
    density: Counter = Counter()
    all_days = set()
    for d in dets:
        dt = detection_datetime(d)
        day = dt.strftime("%Y-%m-%d") if dt else "?"
        all_days.add(day)
        days_per_cell[_cell(d["latitude"], d["longitude"])].add(day)
        density[(_cell(d["latitude"], d["longitude"], 0.05), day)] += 1
    n_days = len(all_days)
    # Persistence is only defined when the record spans >= 3 days.
    persist_min = max(3, math.ceil(0.7 * n_days)) if n_days >= 3 else None
    return {"days_per_cell": days_per_cell, "density": density, "persist_min": persist_min, "n_days": n_days}


def features_for(d: Dict[str, Any], ctx: Dict[str, Any]) -> List[float]:
    dt = detection_datetime(d)
    day = dt.strftime("%Y-%m-%d") if dt else "?"
    if dt:
        solar = (dt.hour + dt.minute / 60.0 + d["longitude"] / 15.0) % 24.0
    else:
        solar = 13.5 if d.get("daynight") != "N" else 1.5
    bright = float(d.get("brightness") or 0.0)
    bg = float(d.get("bright_bg") or 0.0)
    return [
        bright, bg, bright - bg, math.log1p(max(0.0, d.get("frp", 0.0))),
        float(d.get("scan") or 1.0) * float(d.get("track") or 1.0),
        1.0 if d.get("daynight") == "N" else 0.0,
        1.0 if d.get("sensor_family") == "VIIRS" else 0.0,
        abs(d["latitude"]),
        math.sin(2 * math.pi * solar / 24.0), math.cos(2 * math.pi * solar / 24.0),
        float(ctx["density"].get((_cell(d["latitude"], d["longitude"], 0.05), day), 1)),
    ]


def weak_label(d: Dict[str, Any], ctx: Dict[str, Any]) -> int:
    pm = ctx.get("persist_min")
    if pm and len(ctx["days_per_cell"].get(_cell(d["latitude"], d["longitude"]), ())) >= pm:
        return 2
    low = 30.0 if d.get("sensor_family") == "MODIS" else 31.0
    if d.get("confidence", 100.0) < low:
        return 1
    return 0


def _spatial_groups(dets: List[Dict[str, Any]], block_deg: float = 2.0) -> np.ndarray:
    return np.array([hash((int(d["latitude"] // block_deg), int(d["longitude"] // block_deg))) for d in dets])


class HotspotClassifier:
    def __init__(self):
        self.model = None
        self.meta: Dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        if MODEL_PATH.exists():
            try:
                import joblib
                self.model = joblib.load(MODEL_PATH)
                self.meta = json.loads(META_PATH.read_text()) if META_PATH.exists() else {}
            except Exception as exc:
                print(f"[hotspot_classifier] could not load model: {exc}")
                self.model = None

    @property
    def is_trained(self) -> bool:
        return self.model is not None

    def train(self, dets: List[Dict[str, Any]], max_samples: int = 60000, seed: int = 42) -> Dict[str, Any]:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import average_precision_score, classification_report, f1_score
        from sklearn.model_selection import GroupShuffleSplit
        import joblib

        if len(dets) < 200:
            return {"status": "INSUFFICIENT_DATA", "detail": f"Need >= 200 detections, got {len(dets)}."}

        ctx = build_context(dets)  # persistence uses the full set
        rng = np.random.default_rng(seed)
        # Natural class distribution (no re-balancing) so predicted class frequencies
        # stay close to the data; rare classes are judged by per-class PR-AUC.
        if len(dets) > max_samples:
            sample = [dets[i] for i in rng.choice(len(dets), size=max_samples, replace=False)]
        else:
            sample = dets

        t0 = time.time()
        X = np.array([features_for(d, ctx) for d in sample], dtype=np.float32)
        y = np.array([weak_label(d, ctx) for d in sample])
        groups = _spatial_groups(sample)
        tr, te = next(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed).split(X, y, groups))

        clf = RandomForestClassifier(
            n_estimators=120, max_depth=16, min_samples_leaf=3,
            n_jobs=-1, random_state=seed,
        )
        clf.fit(X[tr], y[tr])
        proba = clf.predict_proba(X[te])
        pred = clf.classes_[proba.argmax(1)]

        pr_auc = {}
        for ci, c in enumerate(clf.classes_):
            yt = (y[te] == c).astype(int)
            if 0 < yt.sum() < len(yt):
                pr_auc[CLASSES[c]] = round(float(average_precision_score(yt, proba[:, ci])), 4)

        report = classification_report(y[te], pred, labels=list(range(len(CLASSES))),
                                       target_names=CLASSES, output_dict=True, zero_division=0)
        importances = sorted(zip(FEATURES, clf.feature_importances_), key=lambda kv: -kv[1])
        self.model = clf
        self.meta = {
            "status": "TRAINED",
            "model": "RandomForestClassifier",
            "labels": "weak (FIRMS confidence + multi-day persistence)",
            "split": "spatial 2-degree block hold-out (25%)",
            "record_days": ctx["n_days"],
            "persistence_threshold_days": ctx["persist_min"],
            "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "train_seconds": round(time.time() - t0, 2),
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "class_counts": {CLASSES[c]: int((y == c).sum()) for c in range(len(CLASSES))},
            "macro_f1": round(float(f1_score(y[te], pred, average="macro", zero_division=0)), 4),
            "pr_auc": pr_auc,
            "per_class": {k: {m: round(v[m], 4) for m in ("precision", "recall", "f1-score")}
                          for k, v in report.items() if k in CLASSES},
            "feature_importance": [{"feature": f, "importance": round(float(v), 4)} for f, v in importances],
        }
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(clf, MODEL_PATH, compress=3)
        META_PATH.write_text(json.dumps(self.meta, indent=2))
        return self.meta

    def classify(self, dets: List[Dict[str, Any]], context_dets: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        if not self.is_trained or not dets:
            return []
        ctx = build_context(context_dets or dets)
        X = np.array([features_for(d, ctx) for d in dets], dtype=np.float32)
        proba = self.model.predict_proba(X)
        out = []
        for d, p in zip(dets, proba):
            k = int(np.argmax(p))
            out.append({
                "id": d["id"],
                "class": CLASSES[int(self.model.classes_[k])],
                "probability": round(float(p[k]), 3),
            })
        return out


hotspot_classifier = HotspotClassifier()
