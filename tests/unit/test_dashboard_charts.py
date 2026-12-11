import sys

import pandas as pd

from surveillance.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "frontend"))
import charts  # noqa: E402


def _obs():
    periods = [f"2019-{m:02d}" for m in range(1, 13)]
    rows = []
    for code, name in (("PL", "Poland"), ("FR", "France")):
        for i, p in enumerate(periods):
            rows.append({"country_code": code, "country": name, "period": p,
                         "cases": None if (code == "FR" and i == 3) else i * 5})
    return pd.DataFrame(rows)


def test_heatmap_marks_flagged_cells():
    chart = charts.country_month_heatmap(_obs(), {("PL", "2019-09")}, months=6)
    spec = chart.to_dict()
    assert len(spec["layer"]) == 2                      # heatmap + red outlines
    assert all(len(rows) <= 12 for rows in spec["datasets"].values())  # last 6 months only


def test_heatmap_without_flags_has_single_layer():
    assert len(charts.country_month_heatmap(_obs(), set()).to_dict()["layer"]) == 1


def test_observed_vs_expected_adds_band_and_anomaly_points():
    obs = _obs()[lambda d: d["country_code"] == "PL"][["period", "cases"]]
    base = pd.DataFrame({"period": ["2019-10", "2019-11"], "expected": [3.0, 3.0],
                         "upper": [20.0, 20.0]})
    layers = charts.observed_vs_expected(obs, base).to_dict()["layer"]
    assert len(layers) == 4  # band, expected, observed, anomalies (PL 2019-11 = 50 > 20)
    assert len(charts.observed_vs_expected(obs, None).to_dict()["layer"]) == 1


def test_alert_ranking_and_eu_trend():
    alerts = [{"country": "Poland", "severity": "high", "priority_score": 40.0,
               "payload": {"periods": ["2019-01", "2019-02"],
                           "evidence": [{"excess_cases": 10.0}, {"excess_cases": 30.0}]}}]
    spec = charts.alert_ranking(alerts).to_dict()
    assert next(iter(spec["datasets"].values()))[0]["excess_cases"] == 40
    eu = pd.DataFrame({"period": ["2019-01", "2019-02"], "cases": [5, None]})
    assert len(next(iter(charts.eu_trend(eu).to_dict()["datasets"].values()))) == 1
