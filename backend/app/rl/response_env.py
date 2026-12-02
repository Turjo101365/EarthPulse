"""
FireResponseEnv - Gymnasium environment for wildfire response resource allocation.

Scenario: N fire clusters are active in a region, but only K response teams exist.
Whenever a team becomes free, the agent chooses which active cluster it goes to.

State (per cluster, padded to N):
    intensity, growth_rate, exposure (population weight), active flag,
    distance to the deciding team, ETA, time since detection, crews already assigned
plus per-team time-until-free, wind speed, humidity and episode clock.

Action: Discrete(N) - cluster index for the next free team. Contained or padded
clusters are masked out (info["action_mask"]); choosing one is a no-op with a
penalty.

Reward (per decision), following R = -(alpha*T + beta*D + gamma*C + delta*E):
    T  response time of this dispatch (hours)
    D  fire damage accrued since the previous decision (intensity-hours)
    C  resource cost (travel distance, 100 km units)
    E  population exposure accrued since the previous decision
A terminal penalty charges every cluster still burning at the horizon.

Fire dynamics are a deliberately simple simulation: intensity grows
logistically with a rate driven by wind and dryness, and a team on scene
removes intensity at a fixed suppression rate. It exists to train and compare
dispatch policies; it is not a validated fire-behaviour model, and its outputs
must not be used as operational emergency instructions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import gymnasium as gym
from gymnasium import spaces

CLUSTER_FEATS = 8
TEAM_SPEED_KMH = 60.0
SUPPRESSION_RATE = 0.30  # intensity units removed per hour on scene
REGION_KM = 200.0


@dataclass
class RewardWeights:
    alpha: float = 1.0   # response time
    beta: float = 1.0    # damage
    gamma: float = 0.3   # resource cost
    delta: float = 2.0   # exposure
    invalid_action: float = 2.0
    terminal: float = 4.0


@dataclass
class Scenario:
    xy: np.ndarray            # (n, 2) km
    intensity: np.ndarray     # (n,) 0..1
    exposure: np.ndarray      # (n,) 0..1
    detected_at: np.ndarray   # (n,) hours before t=0 (for FIFO ordering)
    team_xy: np.ndarray       # (k, 2) km
    wind_ms: float = 6.0
    humidity_pct: float = 40.0
    labels: List[str] = field(default_factory=list)
    meta: Dict[str, Any] = field(default_factory=dict)


def random_scenario(rng: np.random.Generator, n: int, k: int) -> Scenario:
    n_active = int(rng.integers(max(3, n // 2), n + 1))
    return Scenario(
        xy=rng.uniform(0, REGION_KM, size=(n_active, 2)),
        intensity=rng.beta(2.0, 3.0, size=n_active) * 0.9 + 0.05,
        exposure=rng.beta(1.2, 3.0, size=n_active),
        detected_at=rng.uniform(0, 12, size=n_active),
        team_xy=rng.uniform(0, REGION_KM, size=(k, 2)),
        wind_ms=float(rng.uniform(1, 14)),
        humidity_pct=float(rng.uniform(15, 80)),
    )


def scenario_from_events(events: List[Dict[str, Any]], n: int, k: int, seed: int = 0,
                         weather: Optional[Dict[str, Any]] = None) -> Scenario:
    """
    Builds a scenario from real harmonized fire events: the N strongest events in the
    list become clusters, projected to a local km grid around their centroid. FRP sets
    intensity. Population exposure is NOT in FIRMS, so it is drawn from a seeded
    random generator and flagged as simulated. Teams start at the cluster centroid
    plus jitter (a staging base).
    """
    rng = np.random.default_rng(seed)
    top = sorted(events, key=lambda e: -(e.get("harmonized_frp") or 0))[:n]
    if not top:
        return random_scenario(rng, n, k)
    lat0 = float(np.mean([e["latitude"] for e in top]))
    lon0 = float(np.mean([e["longitude"] for e in top]))
    xy = np.array([[(e["longitude"] - lon0) * 111.32 * math.cos(math.radians(lat0)),
                    (e["latitude"] - lat0) * 111.32] for e in top])
    span = max(1.0, float(np.abs(xy).max()))
    scale = min(1.0, (REGION_KM / 2) / span)
    xy = xy * scale + REGION_KM / 2
    frp = np.array([max(0.1, e.get("harmonized_frp") or 0.1) for e in top])
    intensity = np.clip(np.log1p(frp) / math.log1p(1000.0), 0.05, 0.98)
    w = weather or {}
    return Scenario(
        xy=xy, intensity=intensity,
        exposure=rng.beta(1.2, 3.0, size=len(top)),
        detected_at=rng.uniform(0, 12, size=len(top)),
        team_xy=np.tile([REGION_KM / 2, REGION_KM / 2], (k, 1)) + rng.normal(0, 10, size=(k, 2)),
        wind_ms=float(w.get("wind_speed_ms") or 6.0),
        humidity_pct=float(w.get("relative_humidity_pct") or 40.0),
        labels=[e.get("harmonized_id", f"C{i}") for i, e in enumerate(top)],
        meta={"center_lat": lat0, "center_lon": lon0, "km_scale": scale,
              "exposure": "simulated (no population layer loaded)",
              "weather_source": w.get("source", "default")},
    )


class FireResponseEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, n_clusters: int = 10, n_teams: int = 3, horizon_h: float = 48.0,
                 weights: Optional[RewardWeights] = None, scenario: Optional[Scenario] = None):
        super().__init__()
        self.n, self.k, self.horizon = n_clusters, n_teams, horizon_h
        self.w = weights or RewardWeights()
        self.fixed_scenario = scenario
        self.observation_space = spaces.Box(-1.0, 10.0, shape=(self.n * CLUSTER_FEATS + self.k + 3,), dtype=np.float32)
        self.action_space = spaces.Discrete(self.n)

    # ------------------------------------------------------------------ #
    def reset(self, *, seed: Optional[int] = None, options: Optional[Dict[str, Any]] = None):
        super().reset(seed=seed)
        sc = (options or {}).get("scenario") or self.fixed_scenario or random_scenario(self.np_random, self.n, self.k)
        m = len(sc.intensity)
        assert m <= self.n, "scenario has more clusters than env slots"
        self.sc = sc
        self.m = m
        self.xy = np.zeros((self.n, 2)); self.xy[:m] = sc.xy
        self.intensity = np.zeros(self.n); self.intensity[:m] = sc.intensity
        self.exposure = np.zeros(self.n); self.exposure[:m] = sc.exposure
        self.age = np.zeros(self.n); self.age[:m] = sc.detected_at
        self.valid = np.zeros(self.n, dtype=bool); self.valid[:m] = True
        dryness = 1.0 - sc.humidity_pct / 100.0
        self.growth = np.zeros(self.n)
        self.growth[:m] = 0.05 + 0.06 * sc.wind_ms / 10.0 + 0.08 * dryness + self.np_random.uniform(0, 0.04, m)
        self.crews_on: List[List[int]] = [[] for _ in range(self.n)]
        self.team_xy = sc.team_xy.astype(float).copy()
        self.team_free_at = np.zeros(self.k)
        self.team_arrive = np.zeros(self.k)
        self.team_target = [-1] * self.k
        self.t = 0.0
        self.totals = {"response_time_h": 0.0, "damage": 0.0, "cost": 0.0, "exposure": 0.0, "dispatches": 0,
                       "invalid": 0}
        self.log: List[Dict[str, Any]] = []
        self.team = int(np.argmin(self.team_free_at))
        return self._obs(), self._info()

    # ------------------------------------------------------------------ #
    def active_mask(self) -> np.ndarray:
        return self.valid & (self.intensity > 1e-3)

    def action_mask(self) -> np.ndarray:
        mask = self.active_mask()
        return mask if mask.any() else self.valid.copy()

    def _advance(self, until: float) -> Tuple[float, float]:
        """Integrates fire dynamics from self.t to `until` in 0.25 h steps."""
        damage = exposure = 0.0
        while self.t < until - 1e-9:
            dt = min(0.25, until - self.t)
            # teams arriving on scene
            on_scene = np.zeros(self.n)
            for j in range(self.k):
                tgt = self.team_target[j]
                if tgt >= 0 and self.t >= self.team_arrive[j] - 1e-9:
                    on_scene[tgt] += 1
            act = self.active_mask()
            grow = self.growth * self.intensity * (1 - self.intensity)
            self.intensity = np.where(act, np.clip(self.intensity + dt * (grow - SUPPRESSION_RATE * on_scene), 0, 1), self.intensity)
            self.intensity[self.intensity < 0.02] = 0.0
            damage += float((self.intensity * act).sum() * dt)
            exposure += float((self.intensity * self.exposure * act).sum() * dt)
            # release teams whose fire is out
            for j in range(self.k):
                tgt = self.team_target[j]
                if tgt >= 0 and self.intensity[tgt] <= 0.0 and self.t >= self.team_arrive[j]:
                    self.team_free_at[j] = min(self.team_free_at[j], self.t + dt)
                    self.team_target[j] = -1
            self.t += dt
            self.age += dt
        return damage, exposure

    def step(self, action: int):
        action = int(action)
        j = self.team
        valid = 0 <= action < self.n and self.action_mask()[action] and self.active_mask().any()
        reward = 0.0
        if not valid:
            self.totals["invalid"] += 1
            reward -= self.w.invalid_action
            # team idles for 1 h
            self.team_free_at[j] = self.t + 1.0
        else:
            dist = float(np.linalg.norm(self.team_xy[j] - self.xy[action]))
            travel_h = dist / TEAM_SPEED_KMH
            work_h = self.intensity[action] / SUPPRESSION_RATE + 0.5
            self.team_arrive[j] = self.t + travel_h
            self.team_free_at[j] = self.t + travel_h + work_h
            self.team_target[j] = action
            self.team_xy[j] = self.xy[action]
            cost = dist / 100.0
            reward -= self.w.alpha * travel_h + self.w.gamma * cost
            self.totals["response_time_h"] += travel_h
            self.totals["cost"] += cost
            self.totals["dispatches"] += 1
            self.log.append({"t_h": round(self.t, 2), "team": j, "cluster": action,
                             "label": self.sc.labels[action] if action < len(self.sc.labels) else f"C{action}",
                             "travel_h": round(travel_h, 2), "intensity": round(float(self.intensity[action]), 3),
                             "exposure": round(float(self.exposure[action]), 3)})

        # advance to next decision point: earliest-free team
        nxt = int(np.argmin(self.team_free_at))
        target_t = min(max(self.team_free_at[nxt], self.t), self.horizon)
        damage, exposure = self._advance(target_t)
        # If every team is still busy at the horizon, the clock jumps there.
        reward -= self.w.beta * damage + self.w.delta * exposure
        self.totals["damage"] += damage
        self.totals["exposure"] += exposure

        terminated = not self.active_mask().any()
        truncated = self.t >= self.horizon - 1e-9 and not terminated
        if truncated:
            remaining = float((self.intensity * (1 + self.exposure) * self.active_mask()).sum())
            reward -= self.w.terminal * remaining
        self.team = nxt
        return self._obs(), float(reward), terminated, truncated, self._info()

    # ------------------------------------------------------------------ #
    def _obs(self) -> np.ndarray:
        j = getattr(self, "team", 0)
        d = np.linalg.norm(self.xy - self.team_xy[j], axis=1)
        act = self.active_mask().astype(float)
        feats = np.stack([
            self.intensity, self.growth * 10, self.exposure, act,
            d / REGION_KM, (d / TEAM_SPEED_KMH) / 4.0, np.minimum(self.age, 48) / 48.0,
            self.assigned_counts() / max(1, self.k),
        ], axis=1) * self.valid[:, None]
        team = np.clip((self.team_free_at - self.t) / 12.0, 0, 4)
        glob = np.array([self.sc.wind_ms / 15.0, self.sc.humidity_pct / 100.0, self.t / self.horizon])
        return np.concatenate([feats.ravel(), team, glob]).astype(np.float32)

    def _info(self) -> Dict[str, Any]:
        return {"action_mask": self.action_mask(), "team": getattr(self, "team", 0), "t_h": self.t}

    def assigned_counts(self) -> np.ndarray:
        c = np.zeros(self.n)
        for tgt in getattr(self, "team_target", []):
            if tgt >= 0:
                c[tgt] += 1
        return c

    # Convenience for baselines
    def snapshot(self) -> Dict[str, Any]:
        return {"xy": self.xy, "intensity": self.intensity, "exposure": self.exposure, "growth": self.growth,
                "age": self.age, "team_xy": self.team_xy[self.team], "mask": self.action_mask(),
                "assigned": self.assigned_counts()}
