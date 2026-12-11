from surveillance.agents.alert_writer.agent import write_alerts
from surveillance.agents.alert_writer.prompts import build_user_prompt


def _anomaly(code, period, observed, severity, expected=5.0, upper=20.0):
    return {
        "disease": "Measles", "measure_id": 493023, "country_code": code, "country": code,
        "period": period, "date": f"{period}-01", "observed": observed,
        "expected": expected, "lower": 0.0, "upper": upper,
        "excess_cases": observed - expected, "ratio_to_upper": observed / upper,
        "method": "historical_limits", "severity": severity, "history_periods": 15,
        "anomaly_type": "excess_cases",
    }


def test_one_alert_per_country_with_max_severity(settings):
    state = {
        "run_id": "r1",
        "anomalies": [_anomaly("PL", "2019-01", 25, "low"),
                      _anomaly("PL", "2019-02", 60, "high"),
                      _anomaly("FR", "2019-02", 32, "medium")],
        "correlations": [{"country_code": "PL", "period": "2019-02", "context_score": 2,
                          "interpretation": ["Sustained signal: 2 consecutive months."]}],
        "data_quality": {"last_period": "2019-02", "countries": {"PL": {"missing_ratio": 0.0}}},
        "detection_summary": {"method": "historical_limits", "countries_analysed": 2},
    }
    out = write_alerts(state, settings)
    alerts = out["alerts"]
    assert [a["country_code"] for a in alerts] == ["PL", "FR"]   # ranked by priority
    pl = alerts[0]
    assert pl["severity"] == "high"
    assert pl["periods"] == ["2019-01", "2019-02"]
    assert pl["status"] == "pending_human_review"
    assert "human review" in pl["summary"]
    assert "Sustained signal" in pl["summary"]
    assert any("revised" in n for n in pl["data_quality"]["notes"])  # latest month
    assert out["report"]["alerts_by_severity"] == {"low": 0, "medium": 1, "high": 1}


def test_no_anomaly_report(settings):
    out = write_alerts({"anomalies": []}, settings)
    assert out["alerts"] == []
    assert out["report"]["headline"].startswith("No unusual increase")


def test_llm_without_key_falls_back_to_template(settings, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    settings["agents"]["alert_writer"]["use_llm"] = True
    out = write_alerts({"anomalies": [_anomaly("IT", "2019-05", 90, "high")]}, settings)
    assert out["alerts"][0]["narrative_source"] == "template"


def test_prompt_contains_only_alert_facts(settings):
    alert = write_alerts({"anomalies": [_anomaly("IT", "2019-05", 90, "high")]}, settings)["alerts"][0]
    prompt = build_user_prompt(alert)
    assert '"observed": 90' in prompt and "IT" in prompt
