"""
Footprint-aware MODIS <-> VIIRS spatio-temporal matching.

Why not "same lat/lon"?  MODIS pixels are ~1 km at nadir and grow to ~2 x 4.8 km at
the swath edge; VIIRS I-band pixels are ~375 m and grow to ~0.8 km. A single MODIS
fire pixel therefore usually contains several VIIRS pixels, and the two sensors fly
on different platforms with different overpass times.

Algorithm
---------
1. Split detections by sensor family.
2. For every VIIRS pixel, find candidate MODIS pixels with a haversine BallTree.
3. A pair is admissible when
       distance  <= 0.5*diag(MODIS px) + 0.5*diag(VIIRS px) + geolocation error
       |dt|      <= time window (default 120 min). Aqua, S-NPP, NOAA-20 and NOAA-21
                    were designed for the ~13:30 afternoon orbit, but Aqua's orbit has
                    drifted: on the 2026 FIRMS NRT feeds the median Aqua-VIIRS gap of
                    spatially admissible pairs is ~105 min, so a 60 min window misses
                    most real co-observations. Terra (~10:30) is rarely co-observed.
4. Each VIIRS pixel is assigned to its best-scoring admissible MODIS pixel
   (many VIIRS -> one MODIS). Score mixes normalized distance, time gap and
   confidence agreement.
5. Unmatched VIIRS pixels from the same overpass are grouped (DBSCAN, 0.75 km) into
   VIIRS-only events; unmatched MODIS pixels become MODIS-only events.
6. FRP cross-calibration (log-log least squares) is fitted on matched pairs and used
   to express every event in MODIS-equivalent FRP (MODIS has the long baseline).

Original observations are never modified or dropped: every harmonized event keeps
its source MODIS and VIIRS IDs so the matching can be re-run with new parameters.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    from sklearn.neighbors import BallTree
    from sklearn.cluster import DBSCAN
    HAS_SKLEARN = True
except ImportError:  # pragma: no cover - sklearn is a hard requirement
    HAS_SKLEARN = False

try:
    import h3
    HAS_H3 = True
except ImportError:  # pragma: no cover
    HAS_H3 = False

from ..core.hotspot_store import detection_datetime

EARTH_RADIUS_KM = 6371.0088
GEOLOCATION_ERROR_KM = 0.4
MATCHER_VERSION = "footprint-v1"


def _pixel_diag_km(rec: Dict[str, Any]) -> float:
    default = 1.0 if rec.get("sensor_family") == "MODIS" else 0.375
    scan = float(rec.get("scan") or default)
    track = float(rec.get("track") or default)
    return math.hypot(scan, track)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def _co_observed(a: List[Dict[str, Any]], a_t: np.ndarray, b: List[Dict[str, Any]], b_t: np.ndarray,
                 tw: float, cell_deg: float = 0.5) -> np.ndarray:
    """For each record in `a`, is there a record in `b` in the same/adjacent grid cell within tw seconds?"""
    out = np.zeros(len(a), dtype=bool)
    if not a or not b:
        return out
    def cells(recs):
        return (np.floor(np.array([r["latitude"] for r in recs]) / cell_deg).astype(np.int64),
                np.floor(np.array([r["longitude"] for r in recs]) / cell_deg).astype(np.int64))
    b_lat, b_lon = cells(b)
    b_index: Dict[Tuple[int, int], np.ndarray] = {}
    order = np.lexsort((b_lon, b_lat))
    keys = np.stack([b_lat[order], b_lon[order]], axis=1)
    bounds = np.flatnonzero(np.any(np.diff(keys, axis=0) != 0, axis=1)) + 1
    for grp in np.split(order, bounds):
        if len(grp):
            t = b_t[grp]
            b_index[(int(b_lat[grp[0]]), int(b_lon[grp[0]]))] = np.sort(np.where(np.isnan(t), -np.inf, t))
    a_lat, a_lon = cells(a)
    a_groups: Dict[Tuple[int, int], List[int]] = defaultdict(list)
    for i, (la, lo) in enumerate(zip(a_lat.tolist(), a_lon.tolist())):
        a_groups[(la, lo)].append(i)
    for (la, lo), idx in a_groups.items():
        parts = [b_index[k] for k in ((la + dy, lo + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) if k in b_index]
        if not parts:
            continue
        times = np.sort(np.concatenate(parts))
        if np.isinf(times[0]):  # undated records count as co-observed
            out[idx] = True
            continue
        at = a_t[idx]
        pos = np.searchsorted(times, at)
        left = np.abs(at - times[np.clip(pos - 1, 0, len(times) - 1)])
        right = np.abs(times[np.clip(pos, 0, len(times) - 1)] - at)
        out[idx] = (np.minimum(left, right) <= tw) | np.isnan(at)
    return out


class FRPCalibration:
    """log(FRP_modis) = a + b * log(FRP_viirs_sum), fitted on matched pairs."""

    def __init__(self, intercept: float = 0.0, slope: float = 1.0, r: float = 0.0, n: int = 0):
        self.intercept, self.slope, self.r, self.n = intercept, slope, r, n

    @classmethod
    def fit(cls, modis_frp: List[float], viirs_frp: List[float]) -> "FRPCalibration":
        m = np.asarray(modis_frp, dtype=float)
        v = np.asarray(viirs_frp, dtype=float)
        ok = (m > 0) & (v > 0)
        if ok.sum() < 8:
            return cls(n=int(ok.sum()))
        x, y = np.log(v[ok]), np.log(m[ok])
        slope, intercept = np.polyfit(x, y, 1)
        r = float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else 0.0
        # Guard against degenerate fits on tiny / noisy samples
        if not (0.2 <= slope <= 3.0):
            return cls(n=int(ok.sum()), r=r)
        return cls(float(intercept), float(slope), r, int(ok.sum()))

    def to_modis_equivalent(self, viirs_frp: float) -> float:
        if viirs_frp <= 0:
            return 0.0
        return float(math.exp(self.intercept + self.slope * math.log(viirs_frp)))

    def as_dict(self) -> Dict[str, Any]:
        return {
            "model": "log(FRP_MODIS) = a + b*log(sum FRP_VIIRS)",
            "intercept_a": round(self.intercept, 4),
            "slope_b": round(self.slope, 4),
            "pearson_r_log": round(self.r, 4),
            "pairs_used": self.n,
            "identity_fallback": self.n < 8 or (self.intercept == 0.0 and self.slope == 1.0),
        }


class ModisViirsMatcher:
    def __init__(
        self,
        time_window_min: float = 120.0,
        geolocation_error_km: float = GEOLOCATION_ERROR_KM,
        viirs_group_eps_km: float = 0.75,
        h3_resolution: int = 5,
    ):
        self.time_window_min = time_window_min
        self.geo_err = geolocation_error_km
        self.viirs_group_eps_km = viirs_group_eps_km
        self.h3_resolution = h3_resolution

    # ------------------------------------------------------------------ #
    def match(self, detections: List[Dict[str, Any]]) -> Dict[str, Any]:
        modis = [d for d in detections if d.get("sensor_family") == "MODIS"]
        viirs = [d for d in detections if d.get("sensor_family") == "VIIRS"]
        other = [d for d in detections if d.get("sensor_family") not in ("MODIS", "VIIRS")]

        self._dt = {id(d): detection_datetime(d) for d in detections}
        m_times = np.array([self._ts(d) for d in modis], dtype=float)
        v_times = np.array([self._ts(d) for d in viirs], dtype=float)

        assignment: Dict[int, Tuple[int, float, float, float]] = {}  # v_idx -> (m_idx, score, dist, dt)
        co_observed_m = np.zeros(len(modis), dtype=bool)
        co_observed_v = np.zeros(len(viirs), dtype=bool)

        if modis and viirs and HAS_SKLEARN:
            m_rad = np.radians([[d["latitude"], d["longitude"]] for d in modis])
            v_rad = np.radians([[d["latitude"], d["longitude"]] for d in viirs])
            tree = BallTree(m_rad, metric="haversine")
            m_diag = np.array([_pixel_diag_km(d) for d in modis])
            max_tol = 0.5 * float(m_diag.max()) + 0.5 * 1.2 + self.geo_err
            idx_lists, dist_lists = tree.query_radius(v_rad, r=max_tol / EARTH_RADIUS_KM, return_distance=True)

            tw = self.time_window_min * 60.0
            m_conf = np.array([d["confidence"] for d in modis])
            v_conf = np.array([d["confidence"] for d in viirs])
            v_half = np.array([0.5 * _pixel_diag_km(d) for d in viirs])
            for vi, (cands, dists) in enumerate(zip(idx_lists, dist_lists)):
                if len(cands) == 0:
                    continue
                dkm = dists * EARTH_RADIUS_KM
                dt = np.abs(v_times[vi] - m_times[cands])
                dt = np.where(np.isnan(dt), 0.0, dt)
                tol = 0.5 * m_diag[cands] + v_half[vi] + self.geo_err
                ok = (dt <= tw) & (dkm <= tol)
                if not ok.any():
                    continue
                conf_agree = 1.0 - np.abs(m_conf[cands] - v_conf[vi]) / 100.0
                score = 0.6 * (1 - dkm / tol) + 0.25 * (1 - dt / tw if tw else 1.0) + 0.15 * conf_agree
                score = np.where(ok, score, -np.inf)
                k = int(np.argmax(score))
                assignment[vi] = (int(cands[k]), float(score[k]), float(dkm[k]), float(dt[k]) / 60.0)

            # Co-observation: both sensors imaged the same area (same or adjacent 0.5 deg
            # grid cell, i.e. roughly within 25-55 km) within the time window.
            co_observed_m = _co_observed(modis, m_times, viirs, v_times, tw)
            co_observed_v = _co_observed(viirs, v_times, modis, m_times, tw)

        # ---------------- Build harmonized events ---------------- #
        by_modis: Dict[int, List[int]] = defaultdict(list)
        for vi, (mi, *_rest) in assignment.items():
            by_modis[mi].append(vi)

        calib = FRPCalibration.fit(
            [modis[mi]["frp"] for mi in by_modis],
            [sum(viirs[vi]["frp"] for vi in vis) for vis in by_modis.values()],
        )

        events: List[Dict[str, Any]] = []
        for mi, m in enumerate(modis):
            vis = by_modis.get(mi, [])
            events.append(self._event(m, [viirs[v] for v in vis], [assignment[v] for v in vis], calib))

        unmatched_v = [vi for vi in range(len(viirs)) if vi not in assignment]
        for group in self._group_viirs(viirs, unmatched_v):
            events.append(self._event(None, [viirs[v] for v in group], [], calib))

        for d in other:
            events.append(self._event(None, [], [], calib, custom=d))

        for i, ev in enumerate(events):
            ev["harmonized_id"] = f"HF-{i + 1:07d}"

        matched_m = len(by_modis)
        n_co_m, n_co_v = int(co_observed_m.sum()), int(co_observed_v.sum())
        matched_dists = [a[2] for a in assignment.values()]
        matched_dts = [a[3] for a in assignment.values()]

        metrics = {
            "matcher_version": MATCHER_VERSION,
            "params": {
                "time_window_min": self.time_window_min,
                "geolocation_error_km": self.geo_err,
                "viirs_group_eps_km": self.viirs_group_eps_km,
            },
            "input": {"modis": len(modis), "viirs": len(viirs), "other": len(other)},
            "co_observed": {"modis": n_co_m, "viirs": n_co_v},
            "matched": {"modis": matched_m, "viirs": len(assignment)},
            "modis_match_rate_coobserved": round(matched_m / n_co_m, 4) if n_co_m else None,
            "viirs_match_rate_coobserved": round(len(assignment) / n_co_v, 4) if n_co_v else None,
            "mean_match_distance_km": round(float(np.mean(matched_dists)), 3) if matched_dists else None,
            "mean_time_gap_min": round(float(np.mean(matched_dts)), 2) if matched_dts else None,
            "viirs_pixels_per_modis_match": round(len(assignment) / matched_m, 2) if matched_m else None,
            "frp_calibration": calib.as_dict(),
            "events": {
                "total": len(events),
                "modis_viirs": sum(1 for e in events if e["match_type"] == "MODIS+VIIRS"),
                "modis_only": sum(1 for e in events if e["match_type"] == "MODIS_ONLY"),
                "viirs_only": sum(1 for e in events if e["match_type"] == "VIIRS_ONLY"),
                "other": sum(1 for e in events if e["match_type"] == "OTHER"),
            },
        }
        self._dt = None
        return {"events": events, "metrics": metrics, "calibration": calib}

    # ------------------------------------------------------------------ #
    def _when(self, d: Dict[str, Any]) -> Optional[datetime]:
        cache = getattr(self, "_dt", None)
        if cache is not None and id(d) in cache:
            return cache[id(d)]
        return detection_datetime(d)

    def _ts(self, d: Dict[str, Any]) -> float:
        dt = self._when(d)
        return dt.timestamp() if dt else float("nan")

    def _group_viirs(self, viirs: List[Dict[str, Any]], indices: List[int]) -> List[List[int]]:
        if not indices:
            return []
        buckets: Dict[Tuple[str, str], List[int]] = defaultdict(list)
        for vi in indices:
            v = viirs[vi]
            dt = self._when(v)
            key = (v.get("satellite", ""), dt.strftime("%Y-%m-%dT%H") if dt else "?")
            buckets[key].append(vi)

        groups: List[List[int]] = []
        for members in buckets.values():
            if len(members) == 1 or not HAS_SKLEARN:
                groups.extend([[m] for m in members])
                continue
            coords = np.radians([[viirs[m]["latitude"], viirs[m]["longitude"]] for m in members])
            labels = DBSCAN(
                eps=self.viirs_group_eps_km / EARTH_RADIUS_KM, min_samples=1, metric="haversine", algorithm="ball_tree"
            ).fit_predict(coords)
            g: Dict[int, List[int]] = defaultdict(list)
            for m, lab in zip(members, labels):
                g[int(lab)].append(m)
            groups.extend(g.values())
        return groups

    def _event(
        self,
        m: Optional[Dict[str, Any]],
        vs: List[Dict[str, Any]],
        links: List[Tuple[int, float, float, float]],
        calib: FRPCalibration,
        custom: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if custom is not None:
            base = custom
            lat, lon = base["latitude"], base["longitude"]
            return self._finish(
                lat, lon, "OTHER", base.get("frp", 0.0), None, None, base.get("confidence", 0.0),
                [], [], [base["id"]], self._when(base), base.get("daynight", "D"), None, None, [base.get("satellite")]
            )

        v_frp = sum(v["frp"] for v in vs)
        if vs:
            w = [max(v["frp"], 0.1) for v in vs]
            ws = sum(w)
            lat = sum(v["latitude"] * wi for v, wi in zip(vs, w)) / ws
            lon = sum(v["longitude"] * wi for v, wi in zip(vs, w)) / ws
        else:
            lat, lon = m["latitude"], m["longitude"]

        if m and vs:
            match_type = "MODIS+VIIRS"
            harmonized = m["frp"]
            conf = 100.0 * (1 - (1 - m["confidence"] / 100.0) * (1 - max(v["confidence"] for v in vs) / 100.0))
        elif m:
            match_type, harmonized, conf = "MODIS_ONLY", m["frp"], m["confidence"]
        else:
            match_type = "VIIRS_ONLY"
            harmonized = calib.to_modis_equivalent(v_frp)
            conf = max(v["confidence"] for v in vs)

        times = [t for t in [self._when(m) if m else None] + [self._when(v) for v in vs] if t]
        dn = (m or vs[0]).get("daynight", "D")
        sats = sorted({x.get("satellite") for x in ([m] if m else []) + vs if x})
        return self._finish(
            lat, lon, match_type, harmonized, m["frp"] if m else None, v_frp if vs else None, conf,
            [m["id"]] if m else [], [v["id"] for v in vs], [], min(times) if times else None, dn,
            max((l[2] for l in links), default=None), max((l[3] for l in links), default=None), sats,
        )

    def _finish(self, lat, lon, match_type, harmonized_frp, frp_modis, frp_viirs, conf,
                modis_ids, viirs_ids, other_ids, when: Optional[datetime], dn, dist, dt, sats) -> Dict[str, Any]:
        cell = None
        if HAS_H3:
            try:
                cell = h3.latlng_to_cell(lat, lon, self.h3_resolution)
            except Exception:
                cell = None
        return {
            "latitude": round(lat, 5),
            "longitude": round(lon, 5),
            "match_type": match_type,
            "harmonized_frp": round(float(harmonized_frp or 0.0), 2),
            "frp_modis": round(frp_modis, 2) if frp_modis is not None else None,
            "frp_viirs_sum": round(frp_viirs, 2) if frp_viirs is not None else None,
            "confidence": round(float(conf), 1),
            "modis_ids": modis_ids,
            "viirs_ids": viirs_ids,
            "other_ids": other_ids,
            "n_viirs_pixels": len(viirs_ids),
            "satellites": sats,
            "acq_datetime": when.isoformat() if when else None,
            "acq_date": when.strftime("%Y-%m-%d") if when else None,
            "daynight": dn,
            "max_match_distance_km": round(dist, 3) if dist is not None else None,
            "max_time_gap_min": round(dt, 1) if dt is not None else None,
            "h3_cell": cell,
            "matcher_version": MATCHER_VERSION,
        }


# ---------------------------------------------------------------------- #
# Controlled validation: precision / recall / F1 of the matcher.
# ---------------------------------------------------------------------- #
def evaluate_matcher(
    modis_detections: List[Dict[str, Any]],
    matcher: Optional[ModisViirsMatcher] = None,
    n_samples: int = 400,
    distractor_ratio: float = 1.0,
    seed: int = 7,
) -> Dict[str, Any]:
    """
    Builds a labelled benchmark from real MODIS detections: each sampled MODIS pixel
    gets 1-4 simulated VIIRS pixels inside its footprint with a realistic time
    offset (true matches), plus distractor VIIRS pixels placed 2-15 km away or
    >2 h apart (true non-matches). Reports precision / recall / F1 of the pairs the
    matcher recovers. This validates the algorithm; it is NOT a claim about
    real-world agreement between the sensors.
    """
    matcher = matcher or ModisViirsMatcher()
    rng = random.Random(seed)
    pool = [d for d in modis_detections if d.get("sensor_family") == "MODIS" and detection_datetime(d)]
    if not pool:
        return {"status": "NO_DATA", "detail": "No MODIS detections with timestamps available."}
    sample = rng.sample(pool, min(n_samples, len(pool)))

    viirs: List[Dict[str, Any]] = []
    truth: set = set()
    for m in sample:
        t0 = detection_datetime(m)
        half = 0.5 * _pixel_diag_km(m)
        for k in range(rng.randint(1, 4)):
            r = rng.uniform(0, half * 0.9)
            ang = rng.uniform(0, 2 * math.pi)
            dlat = (r * math.cos(ang)) / 111.32
            dlon = (r * math.sin(ang)) / (111.32 * max(0.1, math.cos(math.radians(m["latitude"]))))
            vid = f"SIMV-{m['id']}-{k}"
            viirs.append(_sim_viirs(vid, m["latitude"] + dlat, m["longitude"] + dlon,
                                    t0 + timedelta(minutes=rng.uniform(-40, 40)), m["frp"] * rng.uniform(0.2, 0.6)))
            truth.add((m["id"], vid))
        for k in range(int(round(distractor_ratio * rng.randint(0, 2)))):
            vid = f"SIMD-{m['id']}-{k}"
            if rng.random() < 0.5:
                r = rng.uniform(2.0 + half, 15.0)
                ang = rng.uniform(0, 2 * math.pi)
                dlat = (r * math.cos(ang)) / 111.32
                dlon = (r * math.sin(ang)) / (111.32 * max(0.1, math.cos(math.radians(m["latitude"]))))
                viirs.append(_sim_viirs(vid, m["latitude"] + dlat, m["longitude"] + dlon,
                                        t0 + timedelta(minutes=rng.uniform(-30, 30)), rng.uniform(1, 20)))
            else:
                viirs.append(_sim_viirs(vid, m["latitude"], m["longitude"],
                                        t0 + timedelta(hours=rng.uniform(2.5, 10)), rng.uniform(1, 20)))

    result = matcher.match(sample + viirs)
    predicted = set()
    for ev in result["events"]:
        for mid in ev["modis_ids"]:
            for vid in ev["viirs_ids"]:
                predicted.add((mid, vid))

    tp = len(predicted & truth)
    fp = len(predicted - truth)
    fn = len(truth - predicted)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "status": "OK",
        "benchmark": "simulated VIIRS pixels around real MODIS detections",
        "modis_sampled": len(sample),
        "simulated_viirs": len(viirs),
        "true_pairs": len(truth),
        "tp": tp, "fp": fp, "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def _sim_viirs(vid: str, lat: float, lon: float, when: datetime, frp: float) -> Dict[str, Any]:
    return {
        "id": vid, "latitude": lat, "longitude": lon, "frp": frp, "confidence": 70.0,
        "brightness": 330.0, "bright_bg": 295.0, "scan": 0.4, "track": 0.4,
        "sensor_family": "VIIRS", "satellite": "Simulated", "daynight": "D",
        "acq_datetime": when.astimezone(timezone.utc).isoformat(),
    }
