"""
NASA POWER daily weather client (no API key required).

Returns the most recent available daily values for a point:
  T2M (deg C), RH2M (%), WS10M (m/s), WD10M (deg), PRECTOTCORR (mm/day)
NASA POWER lags real time by a few days; the response states the date used.
Results are cached in-process per ~0.5 degree cell for 6 hours.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMS = "T2M,RH2M,WS10M,WD10M,PRECTOTCORR"
_CACHE: Dict[str, Any] = {}


def nasa_power_weather(lat: float, lon: float, timeout: float = 15.0) -> Optional[Dict[str, Any]]:
    key = f"{round(lat * 2) / 2}:{round(lon * 2) / 2}"
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < 6 * 3600:
        return hit[1]

    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=14)
    query = urllib.parse.urlencode({
        "parameters": PARAMS, "community": "AG", "latitude": round(lat, 3), "longitude": round(lon, 3),
        "start": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d"), "format": "JSON",
    })
    try:
        req = urllib.request.Request(f"{POWER_URL}?{query}", headers={"User-Agent": "EarthPulse/3.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        params = data["properties"]["parameter"]
        fill = data.get("header", {}).get("fill_value", -999.0)
        days = sorted(params["T2M"].keys(), reverse=True)
        for day in days:
            vals = {p: params[p].get(day) for p in params}
            if all(v is not None and v != fill for v in vals.values()):
                result = {
                    "source": "NASA POWER (daily, MERRA-2/GEOS-IT)",
                    "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
                    "temperature_c": vals["T2M"],
                    "relative_humidity_pct": vals["RH2M"],
                    "wind_speed_ms": vals["WS10M"],
                    "wind_direction_deg": vals["WD10M"],
                    "precipitation_mm": vals["PRECTOTCORR"],
                }
                _CACHE[key] = (time.time(), result)
                return result
    except Exception as exc:
        print(f"[weather] NASA POWER request failed: {exc}")
    return None
