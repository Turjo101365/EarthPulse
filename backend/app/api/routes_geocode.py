"""Place search."""

import json
import urllib.parse

from fastapi import APIRouter, Query

router = APIRouter()


GEOCODE_CACHE = {}


@router.get("/api/geocode")
async def geocode_query(q: str = Query(..., min_length=2, description="Place or region query")):
    """
    Geocodes arbitrary locations worldwide with OpenStreetMap Photon API.
    """
    clean_q = q.strip().lower()
    if clean_q in GEOCODE_CACHE:
        return {"query": q, "results": GEOCODE_CACHE[clean_q]}

    url = f"https://photon.komoot.io/api/?q={urllib.parse.quote(q)}&limit=6"
    req = urllib.request.Request(url, headers={"User-Agent": "EarthPulse3D/2.0"})
    results = []
    try:
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            data = json.loads(resp.read().decode())
            for feat in data.get("features", []):
                props = feat.get("properties", {})
                coords = feat.get("geometry", {}).get("coordinates", [0, 0])
                name = props.get("name") or props.get("city") or props.get("country")
                if not name:
                    continue
                country = props.get("country", "")
                state = props.get("state", "")
                type_ = props.get("type", "place")

                if type_ in ("country",):
                    alt = 3500000
                elif type_ in ("state", "administrative"):
                    alt = 900000
                elif type_ in ("city", "town"):
                    alt = 120000
                else:
                    alt = 60000

                label = f"{name}"
                if state and state != name:
                    label += f", {state}"
                if country and country != name:
                    label += f", {country}"

                results.append({
                    "name": label,
                    "short_name": name,
                    "country": country,
                    "lon": coords[0],
                    "lat": coords[1],
                    "alt": alt,
                    "type": type_
                })
        GEOCODE_CACHE[clean_q] = results
    except Exception as e:
        return {"query": q, "results": [], "error": str(e)}

    return {"query": q, "results": results}
