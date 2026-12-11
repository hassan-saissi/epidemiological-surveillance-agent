import numpy as np
import pandas as pd

from surveillance.agents.causal_correlator.agent import correlate
from surveillance.agents.causal_correlator.analysis import (
    NEIGHBOURS,
    concurrent_countries,
    lagged_correlation,
    neighbour_signals,
    persistence_months,
    seasonal_profile,
)
from tests.conftest import make_observations


def _an(code, period, observed=50):
    return {"country_code": code, "period": period, "observed": observed}


def test_neighbours_are_symmetric():
    for country, neighbours in NEIGHBOURS.items():
        for n in neighbours:
            assert country in NEIGHBOURS[n]
    assert {"CZ", "SK", "LT", "DE"} <= NEIGHBOURS["PL"]


def test_concurrent_and_neighbour_signals():
    anomalies = [_an("PL", "2019-03"), _an("CZ", "2019-01"), _an("SK", "2019-03"),
                 _an("FR", "2019-04"), _an("LT", "2018-06")]
    target = anomalies[0]
    assert concurrent_countries(target, anomalies) == ["FR", "SK"]
    signals = neighbour_signals(target, anomalies, max_lag=3)
    assert [s["country_code"] for s in signals] == ["CZ", "SK"]  # LT too old, FR not a neighbour
    assert signals[0]["lag_months"] == 2


def test_persistence():
    anomalies = [_an("RO", p) for p in ("2019-01", "2019-02", "2019-03", "2019-05")]
    assert persistence_months(anomalies[2], anomalies) == 3
    assert persistence_months(anomalies[3], anomalies) == 1


def test_lagged_correlation_finds_lead():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2012-01-01", periods=96, freq="MS")
    leader = pd.Series(rng.poisson(20, 96).astype(float), index=idx)
    follower = leader.shift(2).fillna(20)
    best = lagged_correlation(follower, leader, max_lag=3)
    assert best["lag_months"] == 2
    assert best["r"] > 0.9


def test_seasonal_profile():
    idx = pd.date_range("2015-01-01", periods=48, freq="MS")
    s = pd.Series([10 if d.month in (3, 4, 5) else 1 for d in idx], index=idx, dtype=float)
    assert seasonal_profile(s) == [3, 4, 5]


def test_correlate_builds_context(seasonal_values):
    data = pd.DataFrame(
        make_observations("PL", seasonal_values) + make_observations("CZ", seasonal_values)
    )
    anomalies = [_an("CZ", "2019-08"), _an("PL", "2019-09"), _an("PL", "2019-10")]
    cfg = {"max_lag": 3, "min_correlation": 0.5, "persistence_window": 2}
    out = correlate(anomalies, data, 493023, cfg)
    ctx = out[-1]
    assert ctx["country_code"] == "PL" and ctx["persistence_months"] == 2
    assert ctx["neighbour_signals"][0]["country_code"] == "CZ"
    assert ctx["lagged_correlations"]  # identical seasonal curves
    assert ctx["context_score"] >= 3
    assert any("not proof" in note for note in ctx["interpretation"])
