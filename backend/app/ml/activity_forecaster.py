"""
Model 03 - Temporal fire activity forecasting (GRU).

Task: for each region (H3 resolution-2 cell, ~87,000 km^2), use the previous 48 hourly
harmonized-event counts to predict the number of events in the next 24 hours.

* Data: harmonized events from the FIRMS 7-day NRT feed (or a longer user dataset).
* Split: chronological. Windows whose target period ends in the last 24 hours of the
  record are the test set; everything earlier is training. No random shuffling
  across time, so no leakage from the future.
* Model: the GRU predicts a log-ratio correction on top of persistence,
  i.e. log1p(next24) = log1p(last24) + GRU(x). With short records, residual learning
  is far more stable than predicting raw counts.
* Baselines: persistence (next 24h = last 24h) and a Ridge regression on the same lags.
* Metrics: MAE, RMSE and MAPE on counts (MAPE only over windows with >0 events).

A 7-day record is short. Treat the numbers as a working pipeline that improves as
longer history (FIRMS archive downloads) is loaded, not as an operational forecast.
"""

from __future__ import annotations

import os

import json
import math
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import h3
    HAS_H3 = True
except ImportError:  # pragma: no cover
    HAS_H3 = False

try:
    if os.getenv("EARTHPULSE_LITE", "").lower() in ("1", "true", "yes"):
        raise ImportError("PyTorch disabled in EARTHPULSE_LITE mode")
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
MODEL_PATH = ARTIFACT_DIR / "gru_activity_forecaster.pt"
META_PATH = ARTIFACT_DIR / "gru_activity_forecaster.json"

LOOKBACK_H = 48
HORIZON_H = 24
REGION_RES = 2


def region_of(lat: float, lon: float) -> str:
    if HAS_H3:
        return h3.latlng_to_cell(lat, lon, REGION_RES)
    return f"{int(lat // 10)}:{int(lon // 10)}"


def region_center(region: str) -> Tuple[float, float]:
    if HAS_H3 and ":" not in region:
        return h3.cell_to_latlng(region)
    a, b = region.split(":")
    return int(a) * 10 + 5.0, int(b) * 10 + 5.0


def build_hourly_series(events: List[Dict[str, Any]]) -> Tuple[Dict[str, np.ndarray], datetime]:
    times = [datetime.fromisoformat(e["acq_datetime"]) for e in events if e.get("acq_datetime")]
    if not times:
        return {}, datetime.now(timezone.utc)
    t0 = min(times).replace(minute=0, second=0, microsecond=0)
    t1 = max(times).replace(minute=0, second=0, microsecond=0)
    n = int((t1 - t0).total_seconds() // 3600) + 1
    series: Dict[str, np.ndarray] = defaultdict(lambda: np.zeros(n, dtype=np.float32))
    for e in events:
        if not e.get("acq_datetime"):
            continue
        h = int((datetime.fromisoformat(e["acq_datetime"]) - t0).total_seconds() // 3600)
        series[region_of(e["latitude"], e["longitude"])][h] += 1
    return dict(series), t0


def make_windows(series: Dict[str, np.ndarray], min_total: int = 20):
    X, y, last24, end_idx, regions = [], [], [], [], []
    for reg, s in series.items():
        if s.sum() < min_total:
            continue
        for start in range(0, len(s) - LOOKBACK_H - HORIZON_H + 1, 3):
            past = s[start:start + LOOKBACK_H]
            fut = s[start + LOOKBACK_H:start + LOOKBACK_H + HORIZON_H]
            X.append(np.log1p(past))
            y.append(fut.sum())
            last24.append(past[-24:].sum())
            end_idx.append(start + LOOKBACK_H + HORIZON_H)
            regions.append(reg)
    return (np.array(X, dtype=np.float32), np.array(y, dtype=np.float32),
            np.array(last24, dtype=np.float32), np.array(end_idx), regions)


def _metrics(y: np.ndarray, p: np.ndarray) -> Dict[str, float]:
    p = np.maximum(p, 0)
    nz = y > 0
    return {
        "mae": round(float(np.mean(np.abs(y - p))), 3),
        "rmse": round(float(np.sqrt(np.mean((y - p) ** 2))), 3),
        "mape_pct": round(float(np.mean(np.abs(y[nz] - p[nz]) / y[nz]) * 100), 2) if nz.any() else None,
    }


if HAS_TORCH:
    class GRUForecaster(nn.Module):
        def __init__(self, hidden: int = 32):
            super().__init__()
            self.gru = nn.GRU(input_size=3, hidden_size=hidden, batch_first=True)
            self.head = nn.Sequential(nn.Linear(hidden, 32), nn.ReLU(), nn.Linear(32, 1))

        def forward(self, x):  # x: (B, T, 3)
            _, h = self.gru(x)
            return self.head(h[-1]).squeeze(-1)


def _seq_inputs(X: np.ndarray, end_idx: np.ndarray, t0_hour: int) -> np.ndarray:
    """Adds UTC hour-of-day sin/cos channels so the GRU can learn overpass timing."""
    B = len(X)
    hours = (t0_hour + (end_idx[:, None] - HORIZON_H - LOOKBACK_H) + np.arange(LOOKBACK_H)[None, :]) % 24
    ang = 2 * np.pi * hours / 24.0
    return np.stack([X, np.sin(ang), np.cos(ang)], axis=-1).astype(np.float32).reshape(B, LOOKBACK_H, 3)


class ActivityForecaster:
    def __init__(self):
        self.model = None
        self.meta: Dict[str, Any] = {}
        self._load()

    def _load(self):
        if HAS_TORCH and MODEL_PATH.exists():
            try:
                m = GRUForecaster()
                m.load_state_dict(torch.load(MODEL_PATH, map_location="cpu"))
                m.eval()
                self.model = m
                self.meta = json.loads(META_PATH.read_text()) if META_PATH.exists() else {}
            except Exception as exc:
                print(f"[activity_forecaster] could not load: {exc}")

    @property
    def is_trained(self) -> bool:
        return self.model is not None

    def train(self, events: List[Dict[str, Any]], epochs: int = 12, seed: int = 0) -> Dict[str, Any]:
        series, t0 = build_hourly_series(events)
        X, y, last24, end_idx, _ = make_windows(series)
        if len(X) < 50:
            return {"status": "INSUFFICIENT_DATA",
                    "detail": f"Need at least {LOOKBACK_H + HORIZON_H} hours of history in several regions "
                              f"(got {len(X)} windows). Load the FIRMS 7-day feed or a longer archive."}
        cutoff = end_idx.max() - HORIZON_H
        tr, te = end_idx <= cutoff, end_idx > cutoff
        if te.sum() == 0 or tr.sum() < 30:
            return {"status": "INSUFFICIENT_DATA", "detail": "Not enough windows for a chronological split."}

        from sklearn.linear_model import Ridge
        ridge = Ridge(alpha=1.0).fit(X[tr], np.log1p(y[tr]) - np.log1p(last24[tr]))
        ridge_pred = np.expm1(np.log1p(last24[te]) + ridge.predict(X[te]))

        result = {
            "status": "TRAINED" if HAS_TORCH else "BASELINES_ONLY",
            "task": f"next {HORIZON_H}h event count per H3-res{REGION_RES} region from previous {LOOKBACK_H}h",
            "split": "chronological (test = windows ending in the final 24h)",
            "record_start": t0.isoformat(),
            "hours_of_history": int(max(len(s) for s in series.values())),
            "regions": len({r for r in series if series[r].sum() >= 20}),
            "n_train": int(tr.sum()), "n_test": int(te.sum()),
            "baselines": {
                "persistence": _metrics(y[te], last24[te]),
                "ridge_lags": _metrics(y[te], ridge_pred),
            },
        }

        if HAS_TORCH:
            torch.manual_seed(seed)
            seq = _seq_inputs(X, end_idx, t0.hour)
            resid = np.log1p(y) - np.log1p(last24)
            xt = torch.tensor(seq[tr]); yt = torch.tensor(resid[tr].astype(np.float32))
            model = GRUForecaster()
            opt = torch.optim.Adam(model.parameters(), lr=3e-3)
            loss_fn = nn.SmoothL1Loss()
            t_start = time.time()
            n = len(xt)
            for _ in range(epochs):
                perm = torch.randperm(n)
                for i in range(0, n, 128):
                    b = perm[i:i + 128]
                    opt.zero_grad()
                    loss = loss_fn(model(xt[b]), yt[b])
                    loss.backward()
                    opt.step()
            model.eval()
            with torch.no_grad():
                gru_pred = np.expm1(np.log1p(last24[te]) + model(torch.tensor(seq[te])).numpy())
            result["gru"] = _metrics(y[te], gru_pred)
            result["train_seconds"] = round(time.time() - t_start, 2)
            result["epochs"] = epochs
            self.model = model
            ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
            torch.save(model.state_dict(), MODEL_PATH)

        result["trained_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.meta = result
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        META_PATH.write_text(json.dumps(result, indent=2))
        return result

    def forecast(self, events: List[Dict[str, Any]], top_k: int = 15) -> Dict[str, Any]:
        series, t0 = build_hourly_series(events)
        if not series:
            return {"status": "NO_DATA", "regions": []}
        rows = []
        for reg, s in series.items():
            if len(s) < LOOKBACK_H or s.sum() < 5:
                continue
            past = s[-LOOKBACK_H:]
            last24 = float(past[-24:].sum())
            pred, method = last24, "persistence"
            if self.model is not None:
                seq = _seq_inputs(np.log1p(past)[None, :], np.array([len(s) + HORIZON_H]), t0.hour)
                with torch.no_grad():
                    pred = float(np.expm1(math.log1p(last24) + self.model(torch.tensor(seq)).numpy()[0]))
                method = "gru"
            lat, lon = region_center(reg)
            change = (pred - last24) / last24 if last24 else None
            rows.append({
                "region": reg, "latitude": round(lat, 3), "longitude": round(lon, 3),
                "last_24h_events": int(last24), "forecast_next_24h": round(max(0.0, pred), 1),
                "trend": "rising" if change is not None and change > 0.15 else
                         ("falling" if change is not None and change < -0.15 else "stable"),
                "method": method,
            })
        rows.sort(key=lambda r: -r["forecast_next_24h"])
        horizon_start = t0 + timedelta(hours=max(len(s) for s in series.values()))
        return {"status": "OK", "horizon_start": horizon_start.isoformat(), "regions": rows[:top_k],
                "model": self.meta.get("status", "persistence")}


activity_forecaster = ActivityForecaster()
