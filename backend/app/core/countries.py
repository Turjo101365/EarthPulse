"""
Point -> country lookup using Natural Earth 1:110m country polygons
(world-atlas countries-110m TopoJSON, public domain).

The TopoJSON is downloaded once and cached under backend/data/. Lookup uses a
bounding-box prefilter and even-odd ray casting, which is plenty for labelling
fire detections at country level. If the file cannot be loaded, callers get
None and fall back to their previous behaviour.
"""

from __future__ import annotations

import json
from functools import lru_cache
import threading
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

URL = "https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/countries-110m.json"
CACHE = Path(__file__).resolve().parents[2] / "data" / "countries-110m.json"

_lock = threading.Lock()
_index: Optional[List[Tuple[str, Tuple[float, float, float, float], List[np.ndarray]]]] = None
_failed = False


def _decode(topo: Dict) -> List[Tuple[str, List[List[np.ndarray]]]]:
    """Decodes quantized TopoJSON arcs into (name, [polygon rings...]) per country."""
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        a = np.cumsum(np.array(arc, dtype=float), axis=0)
        arcs.append(np.column_stack([a[:, 0] * sx + tx, a[:, 1] * sy + ty]))

    def ring(idx_list):
        pts = []
        for i in idx_list:
            seg = arcs[i] if i >= 0 else arcs[~i][::-1]
            pts.append(seg if not pts else seg[1:])
        return np.vstack(pts)

    out = []
    for geom in topo["objects"]["countries"]["geometries"]:
        name = (geom.get("properties") or {}).get("name")
        if not name or geom.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        polys = geom["arcs"] if geom["type"] == "MultiPolygon" else [geom["arcs"]]
        out.append((name, [[ring(r) for r in poly] for poly in polys]))
    return out


def _load() -> bool:
    global _index, _failed
    if _index is not None:
        return True
    if _failed:
        return False
    with _lock:
        if _index is not None:
            return True
        try:
            if not CACHE.exists():
                CACHE.parent.mkdir(parents=True, exist_ok=True)
                req = urllib.request.Request(URL, headers={"User-Agent": "EarthPulse/3.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    CACHE.write_bytes(resp.read())
            topo = json.loads(CACHE.read_text())
            index = []
            for name, polys in _decode(topo):
                rings = [r for poly in polys for r in poly]  # even-odd over all rings handles holes
                allpts = np.vstack(rings)
                bbox = (allpts[:, 0].min(), allpts[:, 0].max(), allpts[:, 1].min(), allpts[:, 1].max())
                index.append((name, bbox, rings))
            _index = index
            return True
        except Exception as exc:
            print(f"[countries] polygon load failed, falling back: {exc}")
            _failed = True
            return False


def _inside(x: float, y: float, ring: np.ndarray) -> bool:
    xs, ys = ring[:, 0], ring[:, 1]
    xj, yj = np.roll(xs, 1), np.roll(ys, 1)
    cond = (ys > y) != (yj > y)
    with np.errstate(divide="ignore", invalid="ignore"):
        xint = (xj - xs) * (y - ys) / (yj - ys) + xs
    return bool(np.count_nonzero(cond & (x < xint)) % 2)


def country_of(lat: float, lon: float) -> Optional[str]:
    """Returns the country name containing the point, or None (ocean / unknown / not loaded)."""
    if not _load():
        return None
    # ~100 m rounding: detections are revisited by several analytics in one request
    return _country_cached(round(lat, 3), round(lon, 3))


@lru_cache(maxsize=60000)
def _country_cached(lat: float, lon: float) -> Optional[str]:
    for name, (x0, x1, y0, y1), rings in _index:
        if not (x0 <= lon <= x1 and y0 <= lat <= y1):
            continue
        if sum(_inside(lon, lat, r) for r in rings) % 2:
            return name
    return None


def available() -> bool:
    return _load()
