"""
Reinforcement Learning Module
- Legacy scripted suppression dispatcher (PPOSuppressionDispatcher) used by the crisis scenario UI
- FireResponseEnv + trained DQN / PPO agents benchmarked against FIFO, nearest-team-first
  and highest-risk-first baselines (rl_engine)
"""

from .suppression_env import WildfireSuppressionEnv
from .ppo_agent import PPOSuppressionDispatcher, rl_dispatcher
from .response_env import FireResponseEnv, RewardWeights, scenario_from_events
from .engine import RLEngine, rl_engine

__all__ = ["WildfireSuppressionEnv", "PPOSuppressionDispatcher", "rl_dispatcher",
           "FireResponseEnv", "RewardWeights", "scenario_from_events", "RLEngine", "rl_engine"]
