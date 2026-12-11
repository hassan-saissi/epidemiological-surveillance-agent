"""
Contextual analysis functions used by the correlator.

Important: everything here measures ASSOCIATION in time and space between reported
case counts. It can support a hypothesis (e.g. cross-border spread) but never proves
causation; the alert writer states this explicitly.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

# Land borders (plus a few direct sea / tunnel links) between EU/EEA countries + UK,
# using ECDC country codes. Made symmetric below.
_BORDERS = {
    "AT": ["DE", "CZ", "SK", "HU", "SI", "IT", "LI"],
    "BE": ["FR", "NL", "DE", "LU"],
    "BG": ["RO", "EL"],
    "CY": ["EL"],
    "CZ": ["DE", "PL", "SK", "AT"],
    "DE": ["DK", "PL", "CZ", "AT", "FR", "LU", "BE", "NL"],
    "DK": ["DE", "SE"],
    "EE": ["LV", "FI"],
    "ES": ["FR", "PT"],
    "FI": ["SE", "NO", "EE"],
    "FR": ["BE", "LU", "DE", "IT", "ES", "UK"],
    "HR": ["SI", "HU"],
    "HU": ["AT", "SK", "RO", "HR", "SI"],
    "IE": ["UK"],
    "IS": [],
    "IT": ["FR", "AT", "SI", "MT"],
    "LT": ["LV", "PL"],
    "NL": ["BE", "DE"],
    "NO": ["SE", "FI"],
    "PL": ["DE", "CZ", "SK", "LT"],
    "RO": ["HU", "BG"],
    "SI": ["IT", "AT", "HU", "HR"],
    "SK": ["CZ", "PL", "HU", "AT"],
}
NEIGHBOURS: dict[str, set[str]] = {}
for _c, _ns in _BORDERS.items():
    for _n in _ns:
        NEIGHBOURS.setdefault(_c, set()).add(_n)
        NEIGHBOURS.setdefault(_n, set()).add(_c)


def month_index(period: str) -> int:
    """'2019-03' -> 2019*12 + 2 (to compute month differences)."""
    y, m = period.split("-")
    return int(y) * 12 + int(m) - 1


def concurrent_countries(anomaly: dict, anomalies: list[dict], window: int = 1) -> list[str]:
    """Other countries with an anomaly within +/- `window` months."""
    t = month_index(anomaly["period"])
    return sorted({
        a["country_code"] for a in anomalies
        if a["country_code"] != anomaly["country_code"]
        and abs(month_index(a["period"]) - t) <= window
    })


def neighbour_signals(anomaly: dict, anomalies: list[dict], max_lag: int = 3) -> list[dict]:
    """Anomalies in neighbouring countries during the `max_lag` months before (or same month)."""
    t = month_index(anomaly["period"])
    neighbours = NEIGHBOURS.get(anomaly["country_code"], set())
    signals = {}
    for a in anomalies:
        if a["country_code"] not in neighbours:
            continue
        lag = t - month_index(a["period"])
        if 0 <= lag <= max_lag:
            prev = signals.get(a["country_code"])
            if prev is None or lag > prev["lag_months"]:  # keep the earliest signal
                signals[a["country_code"]] = {
                    "country_code": a["country_code"],
                    "period": a["period"],
                    "lag_months": lag,
                    "observed": a["observed"],
                }
    return sorted(signals.values(), key=lambda s: -s["lag_months"])


def lagged_correlation(
    target: pd.Series, other: pd.Series, max_lag: int = 3, min_points: int = 24
) -> dict | None:
    """
    Best Pearson correlation between target(t) and other(t - lag), lag = 0..max_lag,
    on log1p(cases). A positive lag means `other` moves BEFORE `target`.
    """
    best = None
    a_full = np.log1p(target.astype(float))
    for lag in range(0, max_lag + 1):
        b = np.log1p(other.astype(float)).shift(lag)
        pair = pd.concat([a_full, b], axis=1).dropna()
        if len(pair) < min_points or pair.iloc[:, 0].std() == 0 or pair.iloc[:, 1].std() == 0:
            continue
        r, p = stats.pearsonr(pair.iloc[:, 0], pair.iloc[:, 1])
        if best is None or r > best["r"]:
            best = {"lag_months": lag, "r": round(float(r), 3),
                    "p_value": float(f"{p:.3g}"), "n": int(len(pair))}
    return best


def persistence_months(anomaly: dict, anomalies: list[dict]) -> int:
    """Number of consecutive anomalous months for this country, ending at this period."""
    months = {month_index(a["period"]) for a in anomalies
              if a["country_code"] == anomaly["country_code"]}
    t, count = month_index(anomaly["period"]), 0
    while t in months:
        count += 1
        t -= 1
    return count


def seasonal_profile(series: pd.Series, top: int = 3) -> list[int]:
    """Calendar months (1-12) with the highest average number of cases."""
    s = series.dropna()
    if s.empty:
        return []
    by_month = s.groupby(s.index.month).mean()
    return sorted(int(m) for m in by_month.sort_values(ascending=False).index[:top])


def year_over_year(series: pd.Series, period: str) -> dict | None:
    """Cases in `period` vs same month one year earlier."""
    t = pd.Timestamp(f"{period}-01")
    now, before = series.get(t), series.get(t - pd.DateOffset(years=1))
    if now is None or before is None or pd.isna(now) or pd.isna(before):
        return None
    change = None if before == 0 else round((now - before) / before * 100, 1)
    return {"cases": int(now), "cases_previous_year": int(before), "change_percent": change}
