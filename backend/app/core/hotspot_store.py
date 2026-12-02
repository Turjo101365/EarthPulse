"""
Unified hotspot access layer.

Every analytics engine (harmonization, calendar, ML, RL, agents) reads detections
through this module so that they all see the same normalized schema:

    id, latitude, longitude, frp, confidence, brightness, bright_bg, scan, track,
    sensor_family (MODIS | VIIRS | CUSTOM), satellite, daynight, acq_datetime (ISO),
    source_product, processing_version, observation_status

Source priority:
  1. The dataset the user loaded through /api/dataset/load (in-memory store).
  2. Cached NASA FIRMS NRT CSVs under backend/data/firms (downloaded on request).

Nothing here fabricates detections: if neither source has data, an empty list
is returned and callers report "no data".
"""

from __future__ import annotations

import csv
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

FIRMS_CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "firms"

# NASA FIRMS open NRT feeds (no MAP_KEY needed). 24h and 7d windows.
FIRMS_FEEDS: Dict[str, Dict[str, str]] = {
    "MODIS": {
        "24h": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Global_24h.csv",
        "7d": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/modis-c6.1/csv/MODIS_C6_1_Global_7d.csv",
    },
    "VIIRS_SNPP": {
        "24h": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Global_24h.csv",
        "7d": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Global_7d.csv",
    },
    "VIIRS_NOAA20": {
        "24h": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_24h.csv",
        "7d": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-20-viirs-c2/csv/J1_VIIRS_C2_Global_7d.csv",
    },
    "VIIRS_NOAA21": {
        "24h": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Global_24h.csv",
        "7d": "https://firms.modaps.eosdis.nasa.gov/data/active_fire/noaa-21-viirs-c2/csv/J2_VIIRS_C2_Global_7d.csv",
    },
}

# FIRMS satellite codes -> (sensor family, platform name)
SATELLITE_CODES = {
    "T": ("MODIS", "Terra"),
    "TERRA": ("MODIS", "Terra"),
    "A": ("MODIS", "Aqua"),
    "AQUA": ("MODIS", "Aqua"),
    "N": ("VIIRS", "Suomi-NPP"),
    "NPP": ("VIIRS", "Suomi-NPP"),
    "SNPP": ("VIIRS", "Suomi-NPP"),
    "SUOMI-NPP": ("VIIRS", "Suomi-NPP"),
    "N20": ("VIIRS", "NOAA-20"),
    "1": ("VIIRS", "NOAA-20"),
    "NOAA-20": ("VIIRS", "NOAA-20"),
    "N21": ("VIIRS", "NOAA-21"),
    "NOAA-21": ("VIIRS", "NOAA-21"),
}

VIIRS_CONF_MAP = {"l": 30.0, "low": 30.0, "n": 70.0, "nominal": 70.0, "h": 95.0, "high": 95.0}

# In-process cache of parsed FIRMS feeds: window -> (loaded_at, records)
_FIRMS_MEMO: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}


def _f(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def infer_sensor(raw: Dict[str, Any]) -> Tuple[str, str]:
    """Infers (sensor_family, platform) from any FIRMS-like record."""
    fam = str(raw.get("sensor_family") or raw.get("instrument") or "").upper()
    sat = str(raw.get("satellite") or raw.get("sensor") or "").strip().upper()

    if sat in SATELLITE_CODES:
        family, platform = SATELLITE_CODES[sat]
        return (fam if fam in ("MODIS", "VIIRS") else family), platform

    for token, (family, platform) in (
        ("TERRA", ("MODIS", "Terra")),
        ("AQUA", ("MODIS", "Aqua")),
        ("NOAA21", ("VIIRS", "NOAA-21")),
        ("NOAA-21", ("VIIRS", "NOAA-21")),
        ("NOAA20", ("VIIRS", "NOAA-20")),
        ("NOAA-20", ("VIIRS", "NOAA-20")),
        ("SNPP", ("VIIRS", "Suomi-NPP")),
        ("NPP", ("VIIRS", "Suomi-NPP")),
    ):
        if token in sat:
            return family, platform

    if fam in ("MODIS", "VIIRS"):
        return fam, sat.title() or fam
    if "MODIS" in sat:
        return "MODIS", "MODIS"
    if "VIIRS" in sat:
        return "VIIRS", "VIIRS"
    if raw.get("bright_ti4") is not None:
        return "VIIRS", "VIIRS"
    if raw.get("bright_t31") is not None:
        return "MODIS", "MODIS"
    return "CUSTOM", sat or "Unknown"


def detection_datetime(rec: Dict[str, Any]) -> Optional[datetime]:
    """Parses acquisition datetime (UTC) from acq_date/acq_time or timestamp."""
    iso = rec.get("acq_datetime") or rec.get("timestamp")
    if iso:
        try:
            dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    date_s = str(rec.get("acq_date") or "").strip()
    if not date_s:
        return None
    time_s = str(rec.get("acq_time") or "0000").strip().split(".")[0].zfill(4)
    try:
        return datetime.strptime(f"{date_s} {time_s[:4]}", "%Y-%m-%d %H%M").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def normalize_detection(raw: Dict[str, Any], index: int = 0) -> Optional[Dict[str, Any]]:
    """Normalizes a FIRMS CSV row or an in-memory hotspot into the shared schema."""
    lat = _f(raw.get("latitude", raw.get("lat")))
    lon = _f(raw.get("longitude", raw.get("lon")))
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None

    family, platform = infer_sensor(raw)

    conf_raw = raw.get("confidence")
    conf = _f(conf_raw)
    if conf is None:
        conf = VIIRS_CONF_MAP.get(str(conf_raw).strip().lower(), 70.0)

    brightness = _f(raw.get("brightness"), None)
    if brightness is None:
        brightness = _f(raw.get("bright_ti4"), _f(raw.get("brightness_k"), 0.0))
    bright_bg = _f(raw.get("bright_bg"), None)
    if bright_bg is None:
        bright_bg = _f(raw.get("bright_t31"), _f(raw.get("bright_ti5"), 0.0))

    default_px = 1.0 if family == "MODIS" else 0.375
    dt = detection_datetime(raw)
    version = str(raw.get("version") or raw.get("processing_version") or "")

    return {
        "id": str(raw.get("id") or f"{family}-{platform}-{index:07d}"),
        "latitude": round(lat, 5),
        "longitude": round(lon, 5),
        "frp": max(0.0, _f(raw.get("frp"), 0.0) or 0.0),
        "confidence": max(0.0, min(100.0, conf)),
        "brightness": brightness or 0.0,
        "bright_bg": bright_bg or 0.0,
        "scan": _f(raw.get("scan"), default_px) or default_px,
        "track": _f(raw.get("track"), default_px) or default_px,
        "sensor_family": family,
        "satellite": platform,
        "daynight": str(raw.get("daynight") or "D").strip().upper()[:1] or "D",
        "acq_datetime": dt.isoformat() if dt else None,
        "source_product": raw.get("source_product")
        or ("MCD14DL" if family == "MODIS" else ("VNP14IMGTDL" if family == "VIIRS" else "USER")),
        "processing_version": version,
        "observation_status": "NRT" if "NRT" in version.upper() else (raw.get("observation_status") or "UNKNOWN"),
    }


_DOWNLOAD_LOCK = threading.Lock()


def _download(url: str, dest: Path, max_age_hours: float) -> bool:
    # One download at a time: the refresh worker and API requests share the cache,
    # and concurrent writers used to clobber each other's temporary file.
    with _DOWNLOAD_LOCK:
        return _download_locked(url, dest, max_age_hours)


def _download_locked(url: str, dest: Path, max_age_hours: float) -> bool:
    if dest.exists() and dest.stat().st_size > 0 and (time.time() - dest.stat().st_mtime) < max_age_hours * 3600:
        return True
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "EarthPulse/3.0 (NASA FIRMS client)"})
        tmp = dest.with_name(f"{dest.name}.{os.getpid()}.{threading.get_ident()}.part")
        with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, "wb") as out:
            while chunk := resp.read(1 << 16):
                out.write(chunk)
        tmp.replace(dest)
        return True
    except Exception as exc:  # network failures are reported, not raised
        print(f"[hotspot_store] FIRMS download failed for {url}: {exc}")
        return dest.exists()


def load_firms_cache(
    window: str = "24h",
    download: bool = False,
    max_age_hours: float = 3.0,
    cache_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Loads (and optionally refreshes) cached FIRMS NRT feeds for the given window."""
    directory = cache_dir or FIRMS_CACHE_DIR
    memo_key = f"{directory}:{window}"
    newest = 0.0
    records: List[Dict[str, Any]] = []
    paths = []
    for feed, urls in FIRMS_FEEDS.items():
        path = directory / f"{feed}_{window}.csv"
        if download:
            _download(urls[window], path, max_age_hours)
        if path.exists():
            paths.append(path)
            newest = max(newest, path.stat().st_mtime)

    memo = _FIRMS_MEMO.get(memo_key)
    if memo and memo[0] >= newest:
        return memo[1]

    for path in paths:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            for i, row in enumerate(csv.DictReader(fh)):
                rec = normalize_detection(row, i)
                if rec:
                    rec["id"] = f"{path.stem}-{i:07d}"
                    records.append(rec)
    totals: Dict[str, int] = {}
    for r in records:
        totals[r["sensor_family"]] = totals.get(r["sensor_family"], 0) + 1
        totals[r["satellite"]] = totals.get(r["satellite"], 0) + 1
    totals["total"] = len(records)
    records = _apply_cap(records)
    totals["sampled_to"] = len(records)
    FEED_TOTALS[window] = totals
    _FIRMS_MEMO[memo_key] = (newest, records)
    return records


# Full-feed counts recorded before any low-memory sampling, keyed by window
FEED_TOTALS: Dict[str, Dict[str, int]] = {}


def _apply_cap(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Low-memory deployments (FIRMS_MAX_DETECTIONS > 0): keep every MODIS pixel and an
    evenly spaced VIIRS sample, before the records are cached, so the full feed is
    never held in memory.
    """
    cap = int(os.getenv("FIRMS_MAX_DETECTIONS", "0") or 0)
    if not cap or len(records) <= cap:
        return records
    modis = [r for r in records if r["sensor_family"] == "MODIS"]
    viirs = [r for r in records if r["sensor_family"] != "MODIS"]
    room = max(0, cap - len(modis))
    if room == 0:
        return modis[:cap]
    step = max(1, len(viirs) // room)
    return modis + viirs[::step][:room]


def get_working_detections(
    prefer: str = "auto",
    window: str = "24h",
    download: bool = False,
    limit: Optional[int] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Returns (detections, source_label).
    prefer: "auto" (user dataset first, then FIRMS cache), "user", or "firms".
    """
    from ...data_generator import get_all_hotspots

    if prefer in ("auto", "user"):
        user = get_all_hotspots()
        if user:
            out = [r for r in (normalize_detection(h, i) for i, h in enumerate(user)) if r]
            if out:
                return (out[:limit] if limit else out), "user_dataset"
        if prefer == "user":
            return [], "none"

    firms = load_firms_cache(window=window, download=download)
    if firms:
        return (firms[:limit] if limit else firms), f"nasa_firms_nrt_{window}"
    return [], "none"
