"""
Dispatch policies for FireResponseEnv.

Baselines (what an RL agent must beat):
  random              uniform over active clusters
  fifo                oldest detection first
  nearest_team_first  closest active cluster to the free team
  highest_risk_first  max intensity x (1 + exposure) x (1 + growth)

Learned agents (PyTorch):
  dqn  Double DQN with target network, replay buffer and action masking
  ppo  PPO (clipped objective, GAE) with a masked categorical policy
"""

from __future__ import annotations

import os

import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

from .response_env import FireResponseEnv

try:
    if os.getenv("EARTHPULSE_LITE", "").lower() in ("1", "true", "yes"):
        raise ImportError("PyTorch disabled in EARTHPULSE_LITE mode")
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    HAS_TORCH = True
except ImportError:
    HAS_TORCH = False

CHECKPOINT_DIR = Path(__file__).resolve().parent / "checkpoints"
NEG = -1e9


# ---------------------------------------------------------------------- #
# Baselines
# ---------------------------------------------------------------------- #
def _masked_pick(score: np.ndarray, mask: np.ndarray) -> int:
    s = np.where(mask, score, -np.inf)
    return int(np.argmax(s))


def _uncovered(s: Dict[str, Any]) -> np.ndarray:
    """Heuristics prefer clusters no team is heading to; fall back to all active ones."""
    free = s["mask"] & (s["assigned"] == 0)
    return free if free.any() else s["mask"]


def policy_random(env: FireResponseEnv, obs, rng: np.random.Generator) -> int:
    idx = np.flatnonzero(env.action_mask())
    return int(rng.choice(idx))


def policy_fifo(env: FireResponseEnv, obs, rng) -> int:
    s = env.snapshot()
    return _masked_pick(s["age"], _uncovered(s))


def policy_nearest(env: FireResponseEnv, obs, rng) -> int:
    s = env.snapshot()
    d = np.linalg.norm(s["xy"] - s["team_xy"], axis=1)
    return _masked_pick(-d, _uncovered(s))


def policy_highest_risk(env: FireResponseEnv, obs, rng) -> int:
    s = env.snapshot()
    return _masked_pick(s["intensity"] * (1 + s["exposure"]) * (1 + 10 * s["growth"]), _uncovered(s))


BASELINES: Dict[str, Callable] = {
    "random": policy_random,
    "fifo": policy_fifo,
    "nearest_team_first": policy_nearest,
    "highest_risk_first": policy_highest_risk,
}


# ---------------------------------------------------------------------- #
# Networks
# ---------------------------------------------------------------------- #
if HAS_TORCH:
    def mlp(inp: int, out: int, hidden: int = 128) -> nn.Module:
        return nn.Sequential(nn.Linear(inp, hidden), nn.ReLU(), nn.Linear(hidden, hidden), nn.ReLU(),
                             nn.Linear(hidden, out))

    class ActorCritic(nn.Module):
        def __init__(self, obs_dim: int, n_actions: int, hidden: int = 128):
            super().__init__()
            self.pi = mlp(obs_dim, n_actions, hidden)
            self.v = mlp(obs_dim, 1, hidden)

        def dist(self, obs, mask):
            logits = self.pi(obs).masked_fill(~mask, NEG)
            return torch.distributions.Categorical(logits=logits)


def _mask_tensor(mask: np.ndarray):
    return torch.as_tensor(mask, dtype=torch.bool)


# ---------------------------------------------------------------------- #
# DQN
# ---------------------------------------------------------------------- #
def train_dqn(total_steps: int = 30000, n_clusters: int = 10, n_teams: int = 3, seed: int = 0,
              reward_scale: float = 0.1, log_every: int = 2000) -> Dict[str, Any]:
    if not HAS_TORCH:
        return {"status": "UNAVAILABLE", "detail": "PyTorch is not installed."}
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    env = FireResponseEnv(n_clusters, n_teams)
    obs_dim, n_act = env.observation_space.shape[0], env.action_space.n
    q, q_tgt = mlp(obs_dim, n_act), mlp(obs_dim, n_act)
    q_tgt.load_state_dict(q.state_dict())
    opt = torch.optim.Adam(q.parameters(), lr=5e-4)
    gamma, batch, buf_size = 0.97, 128, 50000
    B_o = np.zeros((buf_size, obs_dim), np.float32); B_a = np.zeros(buf_size, np.int64)
    B_r = np.zeros(buf_size, np.float32); B_o2 = np.zeros((buf_size, obs_dim), np.float32)
    B_d = np.zeros(buf_size, np.float32); B_m2 = np.zeros((buf_size, n_act), bool)
    ptr = size = 0
    obs, info = env.reset(seed=int(rng.integers(1 << 30)))
    ep_ret, returns, curve = 0.0, [], []
    t0 = time.time()
    for step in range(total_steps):
        eps = max(0.05, 1.0 - step / (0.5 * total_steps))
        mask = info["action_mask"]
        if rng.random() < eps:
            a = int(rng.choice(np.flatnonzero(mask)))
        else:
            with torch.no_grad():
                qv = q(torch.as_tensor(obs)[None])[0].numpy()
            a = _masked_pick(qv, mask)
        obs2, r, term, trunc, info = env.step(a)
        B_o[ptr], B_a[ptr], B_r[ptr], B_o2[ptr] = obs, a, r * reward_scale, obs2
        B_d[ptr], B_m2[ptr] = float(term or trunc), info["action_mask"]
        ptr = (ptr + 1) % buf_size; size = min(size + 1, buf_size)
        ep_ret += r
        obs = obs2
        if term or trunc:
            returns.append(ep_ret); ep_ret = 0.0
            obs, info = env.reset(seed=int(rng.integers(1 << 30)))

        if size >= 1000:
            idx = rng.integers(0, size, batch)
            o, a_, r_, o2, d, m2 = (torch.as_tensor(B_o[idx]), torch.as_tensor(B_a[idx]), torch.as_tensor(B_r[idx]),
                                     torch.as_tensor(B_o2[idx]), torch.as_tensor(B_d[idx]), torch.as_tensor(B_m2[idx]))
            with torch.no_grad():
                a2 = q(o2).masked_fill(~m2, NEG).argmax(1, keepdim=True)          # double DQN: online selects
                target = r_ + gamma * (1 - d) * q_tgt(o2).gather(1, a2).squeeze(1)  # target evaluates
            qsa = q(o).gather(1, a_[:, None]).squeeze(1)
            loss = F.smooth_l1_loss(qsa, target)
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(q.parameters(), 10.0); opt.step()
            if step % 500 == 0:
                q_tgt.load_state_dict(q.state_dict())
        if (step + 1) % log_every == 0 and returns:
            curve.append({"step": step + 1, "mean_return_last20": round(float(np.mean(returns[-20:])), 2)})

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {"algo": "DQN", "variant": "double DQN + target net + action masking", "steps": total_steps,
            "n_clusters": n_clusters, "n_teams": n_teams, "episodes": len(returns),
            "train_seconds": round(time.time() - t0, 1), "learning_curve": curve,
            "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    torch.save({"state_dict": q.state_dict(), "obs_dim": obs_dim, "n_act": n_act, "meta": meta},
               CHECKPOINT_DIR / "dqn.pt")
    return {"status": "TRAINED", **meta}


# ---------------------------------------------------------------------- #
# PPO
# ---------------------------------------------------------------------- #
def train_ppo(total_steps: int = 60000, n_clusters: int = 10, n_teams: int = 3, seed: int = 0,
              rollout: int = 2048, epochs: int = 6, minibatch: int = 256, reward_scale: float = 0.1) -> Dict[str, Any]:
    if not HAS_TORCH:
        return {"status": "UNAVAILABLE", "detail": "PyTorch is not installed."}
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    env = FireResponseEnv(n_clusters, n_teams)
    obs_dim, n_act = env.observation_space.shape[0], env.action_space.n
    ac = ActorCritic(obs_dim, n_act)
    opt = torch.optim.Adam(ac.parameters(), lr=3e-4)
    gamma, lam, clip, ent_coef, vf_coef = 0.97, 0.95, 0.2, 0.01, 0.5
    obs, info = env.reset(seed=int(rng.integers(1 << 30)))
    ep_ret, returns, curve = 0.0, [], []
    t0 = time.time()
    steps_done = 0
    while steps_done < total_steps:
        O = np.zeros((rollout, obs_dim), np.float32); M = np.zeros((rollout, n_act), bool)
        A = np.zeros(rollout, np.int64); R = np.zeros(rollout, np.float32); D = np.zeros(rollout, np.float32)
        LP = np.zeros(rollout, np.float32); V = np.zeros(rollout + 1, np.float32)
        for t in range(rollout):
            mask = info["action_mask"]
            with torch.no_grad():
                ot = torch.as_tensor(obs)[None]
                dist = ac.dist(ot, _mask_tensor(mask)[None])
                a = dist.sample()
                LP[t] = dist.log_prob(a).item(); V[t] = ac.v(ot).item()
            O[t], M[t], A[t] = obs, mask, a.item()
            obs, r, term, trunc, info = env.step(A[t])
            R[t], D[t] = r * reward_scale, float(term or trunc)
            ep_ret += r
            if term or trunc:
                returns.append(ep_ret); ep_ret = 0.0
                obs, info = env.reset(seed=int(rng.integers(1 << 30)))
        with torch.no_grad():
            V[rollout] = ac.v(torch.as_tensor(obs)[None]).item()
        adv = np.zeros(rollout, np.float32); last = 0.0
        for t in reversed(range(rollout)):
            nonterm = 1.0 - D[t]
            delta = R[t] + gamma * V[t + 1] * nonterm - V[t]
            last = delta + gamma * lam * nonterm * last
            adv[t] = last
        ret = adv + V[:rollout]
        adv_n = (adv - adv.mean()) / (adv.std() + 1e-8)
        tO, tM, tA = torch.as_tensor(O), torch.as_tensor(M), torch.as_tensor(A)
        tLP, tAdv, tRet = torch.as_tensor(LP), torch.as_tensor(adv_n), torch.as_tensor(ret)
        for _ in range(epochs):
            perm = torch.randperm(rollout)
            for i in range(0, rollout, minibatch):
                b = perm[i:i + minibatch]
                dist = ac.dist(tO[b], tM[b])
                ratio = torch.exp(dist.log_prob(tA[b]) - tLP[b])
                pg = -torch.min(ratio * tAdv[b], torch.clamp(ratio, 1 - clip, 1 + clip) * tAdv[b]).mean()
                vl = F.mse_loss(ac.v(tO[b]).squeeze(1), tRet[b])
                loss = pg + vf_coef * vl - ent_coef * dist.entropy().mean()
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(ac.parameters(), 0.5); opt.step()
        steps_done += rollout
        if returns:
            curve.append({"step": steps_done, "mean_return_last20": round(float(np.mean(returns[-20:])), 2)})

    CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
    meta = {"algo": "PPO", "variant": "clipped PPO + GAE + masked categorical policy", "steps": steps_done,
            "n_clusters": n_clusters, "n_teams": n_teams, "episodes": len(returns),
            "train_seconds": round(time.time() - t0, 1), "learning_curve": curve,
            "trained_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    torch.save({"state_dict": ac.state_dict(), "obs_dim": obs_dim, "n_act": n_act, "meta": meta},
               CHECKPOINT_DIR / "ppo.pt")
    return {"status": "TRAINED", **meta}


# ---------------------------------------------------------------------- #
# Loading learned policies
# ---------------------------------------------------------------------- #
def load_learned_policies() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    if not HAS_TORCH:
        return out
    dqn_p, ppo_p = CHECKPOINT_DIR / "dqn.pt", CHECKPOINT_DIR / "ppo.pt"
    if dqn_p.exists():
        ck = torch.load(dqn_p, map_location="cpu", weights_only=False)
        q = mlp(ck["obs_dim"], ck["n_act"]); q.load_state_dict(ck["state_dict"]); q.eval()

        def dqn_policy(env, obs, rng, q=q):
            with torch.no_grad():
                return _masked_pick(q(torch.as_tensor(obs)[None])[0].numpy(), env.action_mask())
        out["dqn"] = {"policy": dqn_policy, "meta": ck["meta"], "obs_dim": ck["obs_dim"]}
    if ppo_p.exists():
        ck = torch.load(ppo_p, map_location="cpu", weights_only=False)
        ac = ActorCritic(ck["obs_dim"], ck["n_act"]); ac.load_state_dict(ck["state_dict"]); ac.eval()

        def ppo_policy(env, obs, rng, ac=ac):
            with torch.no_grad():
                logits = ac.pi(torch.as_tensor(obs)[None])[0].numpy()
            return _masked_pick(logits, env.action_mask())  # greedy at evaluation time
        out["ppo"] = {"policy": ppo_policy, "meta": ck["meta"], "obs_dim": ck["obs_dim"]}
    return out
