"""
Shared pytest fixtures. Tests run offline: FIRMS downloads, the background worker
and NASA POWER calls are disabled, and detections come from a small synthetic
fixture (clearly test-only data, never used by the application).
"""

import os
import random
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("FIRMS_REFRESH_HOURS", "0")
os.environ.setdefault("FIRMS_AUTO_DOWNLOAD", "false")
os.environ.setdefault("LANGSMITH_TRACING", "false")
os.environ.pop("OPENAI_API_KEY", None)


def make_detections(n_fires: int = 60, days: int = 4, seed: int = 1):
    """Fires seen by MODIS (1 pixel) and VIIRS (2-3 pixels inside it), plus VIIRS-only small fires."""
    rng = random.Random(seed)
    t0 = datetime(2026, 11, 20, 13, 0, tzinfo=timezone.utc)
    out = []
    for i in range(n_fires):
        lat, lon = rng.uniform(-20, 10), rng.uniform(-60, -40)
        day = t0 + timedelta(days=i % days)
        frp = rng.uniform(5, 300)
        out.append({"id": f"M{i}", "latitude": lat, "longitude": lon, "frp": frp, "confidence": rng.choice([20, 60, 90]),
                    "brightness": 320 + frp / 10, "bright_t31": 295, "scan": 1.1, "track": 1.0, "satellite": "A",
                    "acq_date": day.strftime("%Y-%m-%d"), "acq_time": day.strftime("%H%M"),
                    "daynight": "D", "version": "6.1NRT"})
        for k in range(rng.randint(2, 3)):
            vt = day + timedelta(minutes=rng.uniform(-100, -60))
            out.append({"id": f"V{i}-{k}", "latitude": lat + rng.uniform(-0.003, 0.003), "longitude": lon + rng.uniform(-0.003, 0.003),
                        "frp": frp * 0.3, "confidence": "nominal", "bright_ti4": 330, "bright_ti5": 295, "scan": 0.4, "track": 0.4,
                        "satellite": "N20", "acq_date": vt.strftime("%Y-%m-%d"), "acq_time": vt.strftime("%H%M"),
                        "daynight": "D", "version": "2.0NRT"})
    for j in range(40):  # VIIRS-only small fires, far from MODIS pixels
        vt = t0 + timedelta(days=j % days, minutes=-80)
        out.append({"id": f"VO{j}", "latitude": rng.uniform(30, 45), "longitude": rng.uniform(100, 120), "frp": rng.uniform(0.5, 4),
                    "confidence": "low" if j % 5 == 0 else "nominal", "bright_ti4": 305, "bright_ti5": 290, "scan": 0.4,
                    "track": 0.4, "satellite": "N21", "acq_date": vt.strftime("%Y-%m-%d"), "acq_time": vt.strftime("%H%M"),
                    "daynight": "N" if j % 2 else "D", "version": "2.0NRT"})
    return out


@pytest.fixture
def raw_detections():
    return make_detections()


@pytest.fixture
def detections(raw_detections):
    from backend.app.core.hotspot_store import normalize_detection
    return [d for d in (normalize_detection(r, i) for i, r in enumerate(raw_detections)) if d]


@pytest.fixture
def loaded_dataset(raw_detections, monkeypatch):
    """Loads the fixture as the active 'user dataset' and resets analytics caches."""
    import backend.data_generator as dg
    from backend.app.analytics import service
    monkeypatch.setattr(dg, "ALL_HOTSPOTS", list(raw_detections))
    service.intelligence_service._cache.clear()
    monkeypatch.setattr("backend.app.analytics.weather.nasa_power_weather", lambda *a, **k: None)
    monkeypatch.setattr("backend.app.agents.tools.nasa_power_weather", lambda *a, **k: None)
    monkeypatch.setattr("backend.app.api.routes_intelligence.nasa_power_weather", lambda *a, **k: None)
    yield raw_detections
    service.intelligence_service._cache.clear()
