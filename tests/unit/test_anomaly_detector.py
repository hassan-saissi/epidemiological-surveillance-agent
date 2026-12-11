import pandas as pd
import pytest

from surveillance.agents.anomaly_detector.agent import detect_anomalies, severity_level
from surveillance.agents.anomaly_detector.prophet_model import prophet_available
from tests.conftest import make_observations

CFG = {
    "method": "historical_limits",
    "evaluation_periods": 12,
    "min_history_periods": 24,
    "min_cases": 10,
    "historical_limits": {"years_back": 5, "z": 2.0},
    "prophet": {"interval_width": 0.95, "yearly_seasonality": True, "log_transform": True},
}


def _df(*series):
    return pd.DataFrame([r for s in series for r in s])


def test_spike_is_detected(seasonal_values):
    values = seasonal_values.copy()
    values[-3] = 80  # October of the last year
    anomalies, baselines, summary = detect_anomalies(_df(make_observations("FR", values)), CFG)
    assert [a["period"] for a in anomalies] == ["2019-10"]
    a = anomalies[0]
    assert a["observed"] == 80 and a["observed"] > a["upper"]
    assert a["severity"] == "high"
    assert len(baselines) == 12
    assert summary["countries_analysed"] == 1


def test_normal_season_is_not_flagged(seasonal_values):
    anomalies, _, _ = detect_anomalies(_df(make_observations("FR", seasonal_values)), CFG)
    assert anomalies == []


def test_small_counts_are_ignored(seasonal_values):
    values = [0] * len(seasonal_values)
    values[-1] = 5  # unusual, but below min_cases
    anomalies, _, _ = detect_anomalies(_df(make_observations("MT", values)), CFG)
    assert anomalies == []


def test_short_history_is_skipped():
    anomalies, _, summary = detect_anomalies(_df(make_observations("LU", [1] * 20)), CFG)
    assert anomalies == []
    assert "LU" in summary["countries_skipped"]


def test_missing_values_are_not_zero(seasonal_values):
    values = seasonal_values.copy()
    values[-1] = None  # not reported: must not be evaluated as 0 or as an anomaly
    _, baselines, _ = detect_anomalies(_df(make_observations("FR", values)), CFG)
    assert all(b["period"] != "2019-12" for b in baselines)


def test_as_of_ignores_later_data(seasonal_values):
    values = seasonal_values.copy()
    values[-1] = 500  # December 2019, after the as_of date
    anomalies, _, summary = detect_anomalies(_df(make_observations("FR", values)), CFG, as_of="2019-06")
    assert anomalies == []
    assert summary["as_of"] == "2019-06"


def test_severity_levels():
    assert severity_level(25, 10) == "high"
    assert severity_level(16, 10) == "medium"
    assert severity_level(11, 10) == "low"


@pytest.mark.skipif(not prophet_available(), reason="prophet not installed")
def test_prophet_detects_spike(seasonal_values):
    values = seasonal_values.copy()
    values[-2] = 150
    cfg = {**CFG, "method": "prophet"}
    anomalies, baselines, summary = detect_anomalies(_df(make_observations("FR", values)), cfg)
    assert summary["method"] == "prophet"
    assert "2019-11" in [a["period"] for a in anomalies]
