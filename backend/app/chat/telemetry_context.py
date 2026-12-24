"""The live numbers the copilot bases its answers on."""

from typing import Any, Dict, Optional

from ...spatial_index import spatial_index


def get_live_telemetry_snapshot() -> Dict[str, Any]:
    """Gathers real-time telemetry metrics from spatial index and FIRMS cache."""
    hotspots = spatial_index.hotspots
    summary = spatial_index.global_summary

    top_hotspots = sorted(hotspots, key=lambda x: x.get("harmonized_frp", 0.0), reverse=True)[:5]
    max_hotspot = top_hotspots[0] if top_hotspots else None

    # Regional Bangladesh count (20.5N to 26.5N, 88.0E to 92.8E)
    bd_hotspots = [
        h for h in hotspots
        if 20.5 <= h.get("latitude", 0) <= 26.5 and 88.0 <= h.get("longitude", 0) <= 92.8
    ]

    return {
        "total_hotspots": len(hotspots),
        "modis_count": summary.get("modis_count", 0),
        "viirs_count": summary.get("viirs_count", 0),
        "avg_frp": round(float(summary.get("avg_frp", 0.0)), 1),
        "max_frp": round(float(summary.get("max_frp", 0.0)), 1),
        "high_risk_count": summary.get("high_risk_count", 0),
        "burned_area_sqkm": round(float(summary.get("burned_area_sqkm", 0.0)), 1),
        "carbon_co2_mt": round(float(summary.get("carbon_co2_mt", 0.0)), 2),
        "total_energy_gw": round(float(summary.get("total_energy_gw", 0.0)), 1),
        "highest_hotspot": max_hotspot,
        "top_hotspots": top_hotspots,
        "bangladesh_count": len(bd_hotspots),
        "bangladesh_hotspots": bd_hotspots[:5]
    }


def describe_telemetry(telemetry: Dict[str, Any], ml_prediction: Optional[Dict[str, Any]] = None) -> str:
    """The live numbers and the model output as text for the language model."""
    text = (
        f"[CURRENT APPLICATION LIVE TELEMETRY]\n"
        f"- Total Active Hotspots Globally: {telemetry.get('total_hotspots', 0):,} "
        f"(MODIS: {telemetry.get('modis_count', 0):,}, VIIRS: {telemetry.get('viirs_count', 0):,})\n"
        f"- Mean Fire Radiative Power (FRP): {telemetry.get('avg_frp', 0.0)} MW\n"
        f"- Global Peak FRP Hotspot: {telemetry.get('max_frp', 0.0)} MW\n"
        f"- Active Hotspots in Bangladesh Sector: {telemetry.get('bangladesh_count', 0)} detections\n"
        f"- Estimated Burned Area: {telemetry.get('burned_area_sqkm', 0.0):,} km²\n"
        f"- Carbon Emissions Released: {telemetry.get('carbon_co2_mt', 0.0)} Mt CO₂\n"
        f"- Aggregate Radiative Energy: {telemetry.get('total_energy_gw', 0.0)} GW\n"
    )
    if ml_prediction:
        text += (
            f"\n[CURRENT XGBOOST SPREAD PREDICTION MODEL OUTPUT]\n"
            f"- Forecast Horizon: {ml_prediction.get('hours_ahead', 24)} hours\n"
            f"- Fire Spread Probability: {ml_prediction.get('spread_probability', 0.0):.2%}\n"
            f"- Rate of Spread (ROS): {ml_prediction.get('ros_km_h', 0.0)} km/h\n"
            f"- Affected Area: {ml_prediction.get('affected_area_km2', 0.0)} km²\n"
        )
    return text
