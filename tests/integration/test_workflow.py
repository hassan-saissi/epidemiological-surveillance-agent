from fastapi.testclient import TestClient

from surveillance.database import repositories as repo
from surveillance.database.connection import get_engine
from surveillance.graph.workflow import run_workflow


def test_full_workflow_detects_2019_outbreaks(settings):
    """Backtest on real ECDC data: as of June 2019 Bulgaria had a large outbreak."""
    state = run_workflow(settings, as_of="2019-06")
    assert state["status"] == "alerts_generated"
    assert state["anomalies"] and state["correlations"] and state["alerts"]
    flagged = {a["country_code"] for a in state["alerts"]}
    assert "BG" in flagged
    assert state["report"]["human_review_required"] is True
    for a in state["alerts"]:
        assert a["evidence"] and a["uncertainty"] and "data_quality" in a


def test_workflow_without_anomaly_skips_correlator(settings):
    state = run_workflow(settings)  # latest data = COVID-19 period, very few cases
    assert state["status"] == "alerts_generated"
    assert state["anomalies"] == []
    assert "correlations" not in state or state["correlations"] == []
    assert state["report"]["alerts"] == 0


def test_workflow_without_data(settings, tmp_path):
    state = run_workflow(settings, raw_dir=str(tmp_path))
    assert state["status"] == "alerts_generated"
    assert state["alerts"] == []
    assert any("no data" in e for e in state["errors"])


def test_save_run_and_api(settings, monkeypatch):
    # Point the whole app (repositories + API) at the temporary test database
    monkeypatch.setenv("DATABASE_URL", settings["database"]["url"])
    get_engine.cache_clear()

    state = run_workflow(settings, as_of="2019-06")
    repo.save_run(state)
    from surveillance.api.routes import app

    client = TestClient(app)
    assert client.get("/health").json()["disease"] == "Measles"
    assert client.get("/runs/latest").json()["run_id"] == state["run_id"]

    alerts = client.get("/alerts").json()
    assert len(alerts) == len(state["alerts"])
    alert_id = alerts[0]["alert_id"]
    reviewed = client.patch(f"/alerts/{alert_id}", json={"status": "confirmed", "reviewer": "tester"})
    assert reviewed.json()["status"] == "confirmed"

    obs = client.get("/observations", params={"country_code": "FR"}).json()
    assert obs and all(o["country_code"] == "FR" for o in obs)
    get_engine.cache_clear()
