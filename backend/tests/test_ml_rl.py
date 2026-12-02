import numpy as np
import pytest

from backend.app.harmonizer.matching import ModisViirsMatcher
from backend.app.ml.activity_forecaster import build_hourly_series, make_windows
from backend.app.ml.anomaly_detector import detect_anomalies
from backend.app.ml.hotspot_classifier import CLASSES, HotspotClassifier
from backend.app.rl.engine import run_episode
from backend.app.rl.policies import BASELINES, HAS_TORCH
from backend.app.rl.response_env import FireResponseEnv, scenario_from_events


def test_anomaly_detector_flags_extreme_cell(detections):
    events = ModisViirsMatcher().match(detections)["events"]
    extreme = [{"latitude": 0.5, "longitude": 20.5, "harmonized_frp": 900.0, "daynight": "N",
                "match_type": "MODIS+VIIRS", "acq_datetime": "2026-11-21T13:00:00+00:00"} for _ in range(300)]
    res = detect_anomalies(events + extreme, top_k=3)
    assert res["status"] == "OK"
    assert res["anomalies"][0]["events"] == 300


def test_forecaster_windows_are_chronological(detections):
    events = ModisViirsMatcher().match(detections)["events"]
    series, _ = build_hourly_series(events)
    assert series and all(len(s) == len(next(iter(series.values()))) for s in series.values())
    X, y, last24, end_idx, _ = make_windows(series, min_total=1)
    assert X.shape[1] == 48 and len(X) == len(y) == len(end_idx)


def test_hotspot_classifier_trains_and_predicts(detections, tmp_path, monkeypatch):
    import backend.app.ml.hotspot_classifier as hc
    monkeypatch.setattr(hc, "MODEL_PATH", tmp_path / "rf.joblib")
    monkeypatch.setattr(hc, "META_PATH", tmp_path / "rf.json")
    clf = HotspotClassifier()
    meta = clf.train(detections * 2)
    assert meta["status"] == "TRAINED"
    out = clf.classify(detections[:10])
    assert len(out) == 10 and all(o["class"] in CLASSES for o in out)


def test_env_masks_and_terminates():
    env = FireResponseEnv(n_clusters=6, n_teams=2)
    obs, info = env.reset(seed=3)
    assert obs.shape == env.observation_space.shape
    assert info["action_mask"].dtype == bool and info["action_mask"].any()
    for name, pol in BASELINES.items():
        ep = run_episode(env, pol, seed=5)
        assert ep["invalid_actions"] == 0, name
        assert np.isfinite(ep["return"])


def test_nearest_beats_random_on_average():
    env = FireResponseEnv()
    near = np.mean([run_episode(env, BASELINES["nearest_team_first"], s)["return"] for s in range(20)])
    rand = np.mean([run_episode(env, BASELINES["random"], s)["return"] for s in range(20)])
    assert near > rand


def test_scenario_from_real_events(detections):
    events = ModisViirsMatcher().match(detections)["events"]
    sc = scenario_from_events(events, n=8, k=3)
    assert len(sc.intensity) == 8 and sc.meta["exposure"].startswith("simulated")
    assert (sc.xy >= 0).all() and (sc.xy <= 200).all()


@pytest.mark.skipif(not HAS_TORCH, reason="PyTorch not installed")
def test_dqn_and_ppo_short_training(tmp_path, monkeypatch):
    import backend.app.rl.policies as pol
    monkeypatch.setattr(pol, "CHECKPOINT_DIR", tmp_path)
    assert pol.train_dqn(total_steps=1500)["status"] == "TRAINED"
    assert pol.train_ppo(total_steps=1024, rollout=512)["status"] == "TRAINED"
    learned = pol.load_learned_policies()
    assert set(learned) == {"dqn", "ppo"}
    env = FireResponseEnv()
    assert run_episode(env, learned["ppo"]["policy"], seed=1)["invalid_actions"] == 0
