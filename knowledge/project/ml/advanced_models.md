---
source: EarthPulse engineering notes (backend/app/ml)
title: EarthPulse Machine Learning Models and Their Limits
category: machine_learning
dataset: FIRMS_GLOBAL
date: 2026-12-02
---

# EarthPulse Machine Learning Models and Their Limits

## Random Forest hotspot classifier
The Random Forest sorts raw detections into vegetation fire, possible false detection and other thermal anomaly. FIRMS near-real-time data has no field-verified type, so the labels are weak labels: a detection below the low-confidence threshold is a possible false detection, and a roughly 1 km cell detected on at least 70 percent of the days in the record is a persistent static source such as a gas flare, volcano or industrial site. Confidence and persistence are not model inputs; the forest learns from brightness temperature, background temperature, FRP, pixel size, day or night, sensor and local detection density. Evaluation uses a spatial hold-out of 2 degree blocks. On seven days of FIRMS data the vegetation fire class reached F1 0.95 and the possible false detection class F1 0.82, while static thermal anomalies were hard to separate from radiometry alone (F1 0.25, PR-AUC 0.34).

## GRU activity forecaster
A gated recurrent unit predicts the number of harmonized fire events in the next 24 hours for each H3 resolution-2 region, using the previous 48 hourly counts and the hour of day. It learns a correction on top of persistence. With a chronological split it reached MAE 24.8 events against 25.8 for persistence and 31.4 for a ridge regression: a modest gain, because seven days is a short record.

## Isolation Forest anomaly detection
The Isolation Forest scores each H3 resolution-4 cell on each UTC day using event count, total and maximum FRP, mean FRP, night fraction, share of VIIRS-only events and departure from the cell's own history. Each flagged cell lists the features above the 99th percentile as reasons. In an injection test with synthetic extreme cell-days it recovered all injected anomalies (recall at K of 1.0).

## Activity risk index
Risk zones rank H3 resolution-3 cells by a weighted mix of event count, total FRP, maximum FRP and night-time persistence, and label them Low, Medium, High or Very High by quantile. The index describes observed fire activity. It is not a validated probability that a new fire will start.

## Fire detection, occurrence and spread are different problems
Hotspot detection says a thermal anomaly was seen. Fire occurrence prediction estimates where fires are likely. Fire spread prediction needs wind, fuel, terrain and fire-front observations. Satellite hotspots alone cannot support reliable spread prediction.
