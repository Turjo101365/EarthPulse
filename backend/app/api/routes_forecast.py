"""Fire spread forecast and model training."""

import time
from typing import Optional

from fastapi import APIRouter, Query

from ..ml import fire_ml_model, fire_spread_predictor

router = APIRouter()


# =========================================================================
# 3. Predictive Spatial ML Endpoints (XGBoost)
# =========================================================================
@router.get("/api/ml/forecast")
async def get_ml_forecast(
    lat: float = Query(37.8651, description="Center latitude"),
    lon: float = Query(-119.5383, description="Center longitude"),
    frp: float = Query(85.0, description="Harmonized Fire Radiative Power (MW)"),
    hours_ahead: int = Query(24, description="Forecast horizon: 24 or 48 hours"),
    wind_speed: float = Query(12.0, description="10m wind speed in m/s"),
    wind_dir: float = Query(225.0, description="Wind direction degrees"),
    slope: float = Query(24.0, description="DEM slope degrees"),
):
    """
    Returns 24h or 48h fire propagation probability grid and draped contour isolines
    computed by the zero-leakage XGBoost spatial model and elliptical Huygens wave simulation.
    """
    forecast = fire_spread_predictor.forecast_spread(
        lat=lat,
        lon=lon,
        frp=frp,
        wind_speed_ms=wind_speed,
        wind_direction_deg=wind_dir,
        dem_slope_deg=slope,
        hours_ahead=hours_ahead
    )
    return forecast


@router.get("/api/ml/metrics")
async def get_ml_model_metrics():
    """
    Returns XGBoost and PyTorch MPS validation metrics, hyperparameters, and feature importances.
    """
    return {
        "model": "XGBoost Classifier (Spatial Block Split)",
        "metrics": fire_ml_model.metrics,
        "firms_model": fire_ml_model.firms_metrics,
        "mps_model": fire_ml_model.mps_metrics,
        "spatial_holdout_block_km": 50,
        "eval_metric": "PR-AUC (Precision-Recall)",
        "scale_pos_weight": 14.2
    }


@router.post("/api/ml/train-firms")
async def trigger_firms_training(
    max_samples_per_sensor: Optional[int] = Query(None, description="Max samples per sensor (null for all ~130k)"),
    n_estimators: int = Query(300, ge=50, le=1000, description="Number of boosting trees"),
    target_engine: str = Query("xgboost_arm64", description="Engine: 'xgboost_arm64' or 'torch_mps'")
):
    """
    Triggers on-demand training of NASA FIRMS active fire data.
    Supports Apple Silicon multi-core ARM64 XGBoost or Apple Metal Performance Shaders (MPS) PyTorch.
    """
    t0 = time.time()
    if target_engine == "torch_mps":
        from ..ml.train_mps_torch import train_firms_mps
        _, report = train_firms_mps(max_samples_per_sensor=max_samples_per_sensor)
        fire_ml_model._load_saved_firms_model()
        return {"engine": "Apple Metal MPS GPU", "report": report, "duration_sec": round(time.time() - t0, 2)}
    else:
        from ..ml.train_firms import train_firms_xgboost
        _, report = train_firms_xgboost(
            max_samples_per_sensor=max_samples_per_sensor,
            n_estimators=n_estimators
        )
        fire_ml_model._load_saved_firms_model()
        return {"engine": "XGBoost ARM64 (Hist Engine)", "report": report, "duration_sec": round(time.time() - t0, 2)}
