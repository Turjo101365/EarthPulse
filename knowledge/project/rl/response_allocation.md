---
source: EarthPulse engineering notes (backend/app/rl)
title: EarthPulse Reinforcement Learning for Fire Response Allocation
category: reinforcement_learning
date: 2026-12-02
---

# EarthPulse Reinforcement Learning for Fire Response Allocation

## Problem
When several fire clusters are active but only a few response teams exist, someone has to decide which cluster each free team goes to next. EarthPulse uses reinforcement learning for this allocation decision. It does not use reinforcement learning for MODIS and VIIRS harmonization.

## Environment
FireResponseEnv is a Gymnasium environment with up to 10 fire clusters and 3 teams. The state holds, per cluster, intensity, growth rate, population exposure, whether it is active, distance and travel time to the deciding team, time since detection and crews already assigned, plus team availability, wind speed, humidity and the clock. The action is the cluster index for the next free team; contained clusters are masked out. The reward follows R = -(alpha T + beta D + gamma C + delta E), where T is response time, D is fire damage accrued, C is travel cost and E is population exposure. Fire dynamics are a simple logistic growth model with a fixed suppression rate. Population exposure is simulated because no population layer is loaded.

## Agents and baselines
A Double DQN with a target network and action masking, and a PPO agent with clipped updates, generalized advantage estimation and a masked categorical policy, are trained on random scenarios. They are compared with four baselines: random, first-in-first-out, nearest team first and highest risk first. Over 200 seeded episodes the mean returns were: nearest team first -42.4, PPO -43.6, DQN -43.9, highest risk first -66.3, first-in-first-out -66.6 and random -81.3. The learned agents match the strongest heuristic within noise and beat the other baselines by about 35 percent.

## Real scenarios and limits
For a region, the strongest harmonized events become the clusters, NASA POWER supplies wind and humidity, and every policy is run on the same scenario to produce a dispatch plan. All results are simulated decision support. They must never be used as operational emergency instructions. Soft Actor-Critic and multi-agent PPO are research extensions that are not implemented.
