"""The crisis response scenario."""

import json

from fastapi import APIRouter

from ..core.live import active_websockets
from ..ml import fire_spread_predictor
from ..rl import rl_dispatcher
from ..telemetry import langsmith_tracer, metrics_manager

router = APIRouter()


# =========================================================================
# 6. Crisis Response Scenario Endpoint (5-Step Tactical Flow)
# =========================================================================
@router.post("/api/scenario/crisis-response")
async def run_crisis_scenario():
    """
    Executes the tactical crisis response scenario:
    'Dry Gale & High-FRP Wildfire Surge along Mountain Ridge'
    Step 1: Harmonizer fuses VIIRS + MODIS pings (112 MW)
    Step 2: XGBoost forecasts 89% spread towards Valley Sector B
    Step 3: RL Agent (PPO) optimizes air tanker & bulldozer dispatch
    Step 4: LangSmith synthesizes commander dispatch order
    Step 5: Telemetry logs 14,200 ha protected and +492.6 reward.
    """
    scenario_lat = 37.8651
    scenario_lon = -119.5383
    frp_calibrated = 112.0

    # Step 1: Harmonization payload
    fused_hotspot = {
        "id": "H3-8826-FRP-112",
        "latitude": scenario_lat,
        "longitude": scenario_lon,
        "h3_cell": "8826d2524dfffff",
        "sensor": "FUSED_MODIS_VIIRS",
        "harmonized_frp": frp_calibrated,
        "risk_level": "CRITICAL",
        "color_hex": "#ff1744",
        "modis_pings_fused": 1,
        "viirs_pings_fused": 3,
        "weather": {
            "wind_speed_ms": 14.5,
            "wind_direction_deg": 230.0,
            "rh_pct": 18.0,
            "dem_slope_deg": 28.0,
            "fwi": 74.2
        }
    }

    # Step 2: XGBoost Spread Forecast
    spread_forecast = fire_spread_predictor.forecast_spread(
        lat=scenario_lat,
        lon=scenario_lon,
        frp=frp_calibrated,
        wind_speed_ms=14.5,
        wind_direction_deg=230.0,
        dem_slope_deg=28.0,
        hours_ahead=4
    )

    # Step 3: RL PPO Dispatch Plan
    rl_plan = rl_dispatcher.solve_dispatch(
        fire_center_lat=scenario_lat,
        fire_center_lon=scenario_lon,
        frp=frp_calibrated,
        threatened_sector="Valley Sector B (420 Homes)",
        num_rollouts=500
    )

    # Step 4: LangSmith Reasoning Trace
    trace = langsmith_tracer.trace_dispatch_explanation(
        hotspot_id="H3-8826-FRP-112",
        rl_action="DISPATCH_AIR_TANKER_2",
        slope_deg=28.0,
        wind_desc="Dry gale updraft 14.5 m/s towards Valley Sector B",
        playbook="Ridge containment scheduled 1.5h ahead of fireline to exploit natural rock barrier."
    )

    # Step 5: Update Telemetry
    metrics_manager.update_rl_stats(reward=492.6, hectares=14200.0)
    metrics_manager.update_frp(1482.0)

    # Broadcast to connected WebSockets
    broadcast_payload = {
        "type": "CRISIS_SCENARIO_TRIGGERED",
        "scenario": "Dry Gale Wildfire Surge",
        "target": {"lat": scenario_lat, "lon": scenario_lon, "alt": 18000},
        "hotspot": fused_hotspot,
        "forecast": spread_forecast,
        "rl_plan": rl_plan,
        "trace": trace
    }
    for ws in list(active_websockets):
        try:
            await ws.send_text(json.dumps(broadcast_payload))
        except Exception:
            pass

    return broadcast_payload
