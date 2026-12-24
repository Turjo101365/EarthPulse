"""Dispatch plans of the reinforcement learning agent."""

from fastapi import APIRouter, Query

from ..rl import rl_dispatcher
from ..telemetry import metrics_manager

router = APIRouter()


# =========================================================================
# 4. Prescriptive Reinforcement Learning Endpoints (PPO)
# =========================================================================
@router.get("/api/rl/dispatch")
async def get_rl_dispatch(
    lat: float = Query(37.8651, description="Fire center latitude"),
    lon: float = Query(-119.5383, description="Fire center longitude"),
    frp: float = Query(112.0, description="Harmonized FRP in MW"),
    sector: str = Query("Valley Sector B", description="Threatened residential sector"),
):
    """
    Solves optimal firefighting resource dispatch using PPO policy rollouts:
    dispatches air tankers, bulldozer firelines, and evacuation corridors.
    """
    dispatch_plan = rl_dispatcher.solve_dispatch(
        fire_center_lat=lat,
        fire_center_lon=lon,
        frp=frp,
        threatened_sector=sector
    )
    # Update Prometheus metrics with policy reward
    metrics_manager.update_rl_stats(
        reward=dispatch_plan["policy_reward"],
        hectares=dispatch_plan["forest_protected_hectares"]
    )
    return dispatch_plan


@router.get("/api/rl/simulate")
async def simulate_rl_episode():
    """
    Runs a test episode in the Gymnasium WildfireSuppressionEnv.
    """
    env = rl_dispatcher.env
    obs, info = env.reset()
    steps_log = []
    total_reward = 0.0

    for step_i in range(8):
        act = [step_i % 4, (step_i * 15) % 256, 0 if step_i < 3 else 1]
        next_obs, reward, terminated, truncated, s_info = env.step(act)
        total_reward += reward
        steps_log.append(s_info)
        if terminated:
            break

    return {
        "status": "COMPLETED",
        "total_reward": round(total_reward, 2),
        "steps_simulated": len(steps_log),
        "last_info": steps_log[-1] if steps_log else {},
    }
