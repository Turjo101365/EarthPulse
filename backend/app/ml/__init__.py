"""
Spatial ML Module: Zero-Leakage XGBoost Fire Spread Prediction
50km Spatial Block Holdout, Dynamic Spread Contours, and PR-AUC Evaluation
"""

from .spatial_split import spatial_block_split
from .model import FirePropagationModel, fire_ml_model
from .predict import FireSpreadPredictor, fire_spread_predictor
from .train_firms import train_firms_xgboost


def train_firms_mps(*args, **kwargs):
    """Lazy wrapper: PyTorch is only imported when this trainer is actually used."""
    from .train_mps_torch import train_firms_mps as _impl
    return _impl(*args, **kwargs)

__all__ = [
    "spatial_block_split",
    "FirePropagationModel",
    "fire_ml_model",
    "FireSpreadPredictor",
    "fire_spread_predictor",
    "train_firms_xgboost",
    "train_firms_mps"
]
