import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from backend.main import app
    with TestClient(app) as c:
        yield c


def test_intel_endpoints(client, loaded_dataset):
    s = client.get("/api/intel/summary").json()
    assert s["source"] == "user_dataset" and s["raw_detections"] == len(loaded_dataset)
    assert s["by_match_type"]["MODIS+VIIRS"] == 60
    assert client.get("/api/intel/calendar").json()["summary"]["days"] >= 4
    assert client.get("/api/intel/sensors").json()["sensors"]["VIIRS"]["detections"] > 0
    h = client.get("/api/intel/harmonization?evaluate=true").json()
    assert h["controlled_benchmark"]["f1"] > 0.95
    z = client.get("/api/intel/risk-zones?region=brazil&top_k=3").json()
    assert z["region"] == "Brazil" and len(z["zones"]) == 3
    assert client.get("/api/intel/summary?region=nowhere").status_code == 404
    assert client.get("/api/intel/summary?region=10,-30,-30,-70").json()["harmonized_events"] > 0


def test_alerts_reports_rl(client, loaded_dataset):
    a = client.get("/api/alerts").json()
    assert a["status"] == "OK" and isinstance(a["alerts"], list)
    html = client.get("/api/reports/fire-summary?format=html&include_rl=false")
    assert html.status_code == 200 and "Fire Activity Report" in html.text
    md = client.get("/api/reports/fire-summary?format=md&include_rl=false").text
    assert md.startswith("# EarthPulse Fire Activity Report")
    rec = client.get("/api/rl/v2/recommend?clusters=6&teams=2").json()
    assert rec["status"] == "OK" and rec["dispatch_plan"]


def test_agent_graph_runs_without_llm(client, loaded_dataset):
    g = client.get("/api/agent/graph").json()
    assert "supervisor" in g["nodes"] and g["tools"]
    r = client.post("/api/agent/chat", json={"message": "Show high-risk fire zones in Brazil and plan an emergency response"}).json()
    nodes = [t["node"] for t in r["metadata"]["trace"]]
    assert nodes[0] == "supervisor" and nodes[-1] == "report"
    assert {"satellite", "prediction", "rl"} <= set(nodes)
    assert r["metadata"]["region"] == "Brazil"
    assert r["action"]["type"] == "fly_to_coords"
    assert "Satellite agent" in r["answer"]
    assert client.post("/api/agent/chat", json={"message": "  "}).status_code == 400


def test_keyword_router_handles_bangla():
    from backend.app.agents.nodes import keyword_plan
    assert "prediction" in keyword_plan("বাংলাদেশে আগুনের ঝুঁকি কেমন?", has_region=True)
    assert keyword_plan("what is FRP", has_region=False)[-1] == "research"


def test_region_resolution_bangla():
    from backend.app.analytics.service import resolve_region
    assert resolve_region("বাংলাদেশে আগুনের ঝুঁকি কেমন?")[0] == "Bangladesh"
    assert resolve_region("fires in Brazil")[0] == "Brazil"
    assert resolve_region("hello")[0] is None
