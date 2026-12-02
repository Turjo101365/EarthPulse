"""
RL decision-support engine: training, benchmarking and scenario recommendations.

All results come from the simulated FireResponseEnv. They compare dispatch
policies under the same assumptions; they are decision-support experiments, not
operational emergency instructions.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Dict, List, Optional

import numpy as np

from .policies import BASELINES, CHECKPOINT_DIR, HAS_TORCH, load_learned_policies, train_dqn, train_ppo
from .response_env import FireResponseEnv, Scenario, random_scenario, scenario_from_events

BENCHMARK_PATH = CHECKPOINT_DIR / "benchmark.json"


def run_episode(env: FireResponseEnv, policy, seed: int, scenario: Optional[Scenario] = None) -> Dict[str, Any]:
    rng = np.random.default_rng(seed + 991)
    obs, info = env.reset(seed=seed, options={"scenario": scenario} if scenario else None)
    total, done = 0.0, False
    while not done:
        a = policy(env, obs, rng)
        obs, r, term, trunc, info = env.step(a)
        total += r
        done = term or trunc
    contained = int((env.valid & (env.intensity <= 0)).sum())
    return {
        "return": total,
        "response_time_h": env.totals["response_time_h"] / max(1, env.totals["dispatches"]),
        "damage": env.totals["damage"],
        "cost": env.totals["cost"],
        "exposure": env.totals["exposure"],
        "containment_rate": contained / max(1, env.m),
        "hours_to_contain_all": env.t if term else None,
        "invalid_actions": env.totals["invalid"],
        "log": env.log,
    }


class RLEngine:
    def __init__(self):
        self._lock = threading.Lock()
        self.training: Dict[str, Any] = {}
        self.learned = load_learned_policies()

    def reload(self):
        self.learned = load_learned_policies()

    def policies(self, env: Optional[FireResponseEnv] = None) -> Dict[str, Any]:
        """Baselines plus every learned agent whose network fits this env's observation size."""
        pol = dict(BASELINES)
        for name, d in self.learned.items():
            if env is None or d.get("obs_dim") == env.observation_space.shape[0]:
                pol[name] = d["policy"]
        return pol

    def _env_for(self, n_clusters: int, n_teams: int) -> FireResponseEnv:
        # Learned agents were trained with 10 cluster slots; smaller scenarios are padded.
        return FireResponseEnv(max(10, n_clusters), n_teams)

    def status(self) -> Dict[str, Any]:
        bench = json.loads(BENCHMARK_PATH.read_text()) if BENCHMARK_PATH.exists() else None
        return {
            "torch_available": HAS_TORCH,
            "baselines": list(BASELINES),
            "learned": {k: v["meta"] for k, v in self.learned.items()},
            "training": self.training,
            "last_benchmark": bench,
            "research_extensions_not_implemented": ["SAC (continuous budget allocation)", "MAPPO (multi-agent)"],
        }

    # ------------------------------------------------------------------ #
    def train(self, algo: str, steps: Optional[int] = None, seed: int = 0) -> Dict[str, Any]:
        algo = algo.lower()
        if algo not in ("dqn", "ppo"):
            return {"status": "ERROR", "detail": "algo must be 'dqn' or 'ppo'"}
        with self._lock:
            if self.training.get(algo, {}).get("status") == "RUNNING":
                return {"status": "ALREADY_RUNNING"}
            self.training[algo] = {"status": "RUNNING", "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        try:
            res = train_dqn(total_steps=steps or 100000, seed=seed) if algo == "dqn" else \
                train_ppo(total_steps=steps or 250000, seed=seed)
            self.reload()
        except Exception as exc:  # surface failures to the API
            res = {"status": "ERROR", "detail": str(exc)}
        with self._lock:
            self.training[algo] = {"status": res.get("status"), "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        return res

    def benchmark(self, episodes: int = 100, seed: int = 12345, n_clusters: int = 10, n_teams: int = 3) -> Dict[str, Any]:
        env = FireResponseEnv(n_clusters, n_teams)
        results = {}
        for name, pol in self.policies(env).items():
            eps = [run_episode(env, pol, seed + i) for i in range(episodes)]
            results[name] = {
                "mean_return": round(float(np.mean([e["return"] for e in eps])), 2),
                "std_return": round(float(np.std([e["return"] for e in eps])), 2),
                "mean_response_time_h": round(float(np.mean([e["response_time_h"] for e in eps])), 3),
                "mean_damage": round(float(np.mean([e["damage"] for e in eps])), 2),
                "mean_cost": round(float(np.mean([e["cost"] for e in eps])), 2),
                "mean_exposure": round(float(np.mean([e["exposure"] for e in eps])), 3),
                "containment_rate": round(float(np.mean([e["containment_rate"] for e in eps])), 3),
                "invalid_actions": int(sum(e["invalid_actions"] for e in eps)),
            }
        ranking = sorted(results, key=lambda k: -results[k]["mean_return"])
        out = {
            "episodes": episodes, "seed": seed, "n_clusters": n_clusters, "n_teams": n_teams,
            "reward": "R = -(alpha*T + beta*D + gamma*C + delta*E), alpha=1, beta=1, gamma=0.3, delta=2",
            "results": results, "ranking": ranking,
            "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "note": "Same seeded scenarios for every policy. Simulated environment, not field data.",
        }
        CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
        BENCHMARK_PATH.write_text(json.dumps(out, indent=2))
        return out

    def recommend(self, events: List[Dict[str, Any]], n_clusters: int = 10, n_teams: int = 3,
                  weather: Optional[Dict[str, Any]] = None, seed: int = 0) -> Dict[str, Any]:
        """Runs every policy on one scenario built from real events and returns the best plan."""
        sc = scenario_from_events(events, n_clusters, n_teams, seed=seed, weather=weather)
        env = self._env_for(n_clusters, n_teams)
        compare = {}
        policies = self.policies(env)
        skipped = [k for k in self.learned if k not in policies]
        for name, pol in policies.items():
            if name == "random":
                continue
            ep = run_episode(env, pol, seed, scenario=sc)
            compare[name] = ep
        best = max(compare, key=lambda k: compare[k]["return"])
        top = sorted(events, key=lambda e: -(e.get("harmonized_frp") or 0))[:n_clusters]
        by_label = {e.get("harmonized_id"): e for e in top}
        plan = []
        for step in compare[best]["log"][:15]:
            ev = by_label.get(step["label"], {})
            plan.append({**step, "latitude": ev.get("latitude"), "longitude": ev.get("longitude"),
                         "harmonized_frp": ev.get("harmonized_frp")})
        return {
            "status": "OK",
            "best_policy": best,
            "policy_comparison": {k: {m: (round(v[m], 3) if isinstance(v[m], float) else v[m])
                                      for m in ("return", "response_time_h", "damage", "cost", "exposure",
                                                "containment_rate", "hours_to_contain_all")}
                                  for k, v in compare.items()},
            "dispatch_plan": plan,
            "scenario": {"clusters": len(sc.intensity), "teams": n_teams, "wind_ms": sc.wind_ms,
                         "humidity_pct": sc.humidity_pct, **sc.meta},
            "learned_agents_skipped": skipped,
            "disclaimer": "Simulated decision-support output. Not an operational dispatch order.",
        }


rl_engine = RLEngine()
