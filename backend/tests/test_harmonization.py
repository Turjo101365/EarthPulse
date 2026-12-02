from backend.app.core.hotspot_store import infer_sensor, normalize_detection
from backend.app.harmonizer.fire_calendar import build_fire_calendar
from backend.app.harmonizer.matching import ModisViirsMatcher, evaluate_matcher


def test_infer_sensor_from_firms_codes():
    assert infer_sensor({"satellite": "T"}) == ("MODIS", "Terra")
    assert infer_sensor({"satellite": "A"}) == ("MODIS", "Aqua")
    assert infer_sensor({"satellite": "N20"}) == ("VIIRS", "NOAA-20")
    assert infer_sensor({"satellite": "N21"}) == ("VIIRS", "NOAA-21")
    assert infer_sensor({"satellite": "X", "bright_ti4": 300})[0] == "VIIRS"


def test_normalize_rejects_bad_coordinates():
    assert normalize_detection({"latitude": 95, "longitude": 10}) is None
    rec = normalize_detection({"latitude": 1, "longitude": 2, "confidence": "high", "satellite": "N",
                               "acq_date": "2026-01-01", "acq_time": "130", "version": "2.0NRT"})
    assert rec["confidence"] == 95.0 and rec["observation_status"] == "NRT"
    assert rec["acq_datetime"].startswith("2026-01-01T01:30")


def test_matcher_links_viirs_pixels_to_modis_and_keeps_provenance(detections):
    res = ModisViirsMatcher().match(detections)
    m = res["metrics"]
    both = [e for e in res["events"] if e["match_type"] == "MODIS+VIIRS"]
    assert m["matched"]["modis"] == m["input"]["modis"] == 60
    assert all(len(e["modis_ids"]) == 1 and len(e["viirs_ids"]) >= 2 for e in both)
    # every original detection is referenced exactly once
    ids = [i for e in res["events"] for i in e["modis_ids"] + e["viirs_ids"]]
    assert sorted(ids) == sorted(d["id"] for d in detections)


def test_time_window_excludes_distant_overpasses(detections):
    res = ModisViirsMatcher(time_window_min=30).match(detections)
    assert res["metrics"]["matched"]["modis"] == 0


def test_controlled_benchmark_f1(detections):
    out = evaluate_matcher(detections, n_samples=60)
    assert out["status"] == "OK" and out["f1"] > 0.95


def test_fire_calendar_counts(detections):
    res = ModisViirsMatcher().match(detections)
    cal = build_fire_calendar(res["events"])
    assert cal["summary"]["total_events"] == len(res["events"])
    assert sum(d["modis_viirs"] for d in cal["daily"]) == 60
    bbox = {"north": 50, "south": 25, "east": 125, "west": 95}
    assert build_fire_calendar(res["events"], bbox)["summary"]["total_events"] == 40


def test_country_lookup_uses_real_borders():
    import pytest
    from backend.app.core.countries import available, country_of
    if not available():
        pytest.skip("Natural Earth polygons not reachable")
    assert country_of(23.8, 90.4) == "Bangladesh"
    assert country_of(45.0, 126.5) == "China"      # previously snapped to the Japan anchor
    assert country_of(0.0, -30.0) is None          # open ocean
