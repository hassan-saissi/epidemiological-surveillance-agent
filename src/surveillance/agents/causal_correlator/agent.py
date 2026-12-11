"""
Agent 3 - Contextual (causal) correlator.

For each anomaly, looks for context in the ECDC data that makes the signal more or
less credible:
  * simultaneous anomalies in other countries (multi-country event)
  * anomalies in neighbouring countries shortly before (possible spread)
  * historical lagged correlation with neighbours
  * persistence over consecutive months
  * typical measles season of the country
  * trend of the EU/EEA total and of the other collected measures
"""

from __future__ import annotations

import pandas as pd

from surveillance.agents.causal_correlator.analysis import (
    NEIGHBOURS,
    concurrent_countries,
    lagged_correlation,
    neighbour_signals,
    persistence_months,
    seasonal_profile,
    year_over_year,
)
from surveillance.agents.collector.agent import primary_measure_id
from surveillance.config import get_settings
from surveillance.data_pipeline.normalization import from_records
from surveillance.graph.state import SurveillanceState

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
               "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _series_by_country(data: pd.DataFrame) -> dict[str, pd.Series]:
    out = {}
    for code, g in data.groupby("country_code"):
        s = pd.Series(
            pd.to_numeric(g["cases"], errors="coerce").astype(float).values,
            index=pd.to_datetime(g["date"]),
        ).sort_index()
        out[code] = s
    return out


def correlate(
    anomalies: list[dict], data: pd.DataFrame, primary_id: int, cfg: dict,
    as_of: str | None = None,
) -> list[dict]:
    if not anomalies or data.empty:
        return []

    max_lag = cfg.get("max_lag", 3)
    min_r = cfg.get("min_correlation", 0.5)

    primary = data[data["measure_id"] == primary_id]
    if as_of:  # never use data "from the future" when backtesting
        primary = primary[primary["period"] <= as_of]
    countries = _series_by_country(primary[~primary["is_aggregate"].astype(bool)])
    aggregates = _series_by_country(primary[primary["is_aggregate"].astype(bool)])
    eu_series = next(iter(aggregates.values()), None)
    others = data[data["measure_id"] != primary_id]

    corr_cache: dict[tuple[str, str], dict | None] = {}
    results = []

    for an in anomalies:
        code, period = an["country_code"], an["period"]
        series = countries.get(code, pd.Series(dtype=float))

        # Historical lagged correlation with each neighbour (cached per pair)
        lagged = []
        for nb in sorted(NEIGHBOURS.get(code, set())):
            if nb not in countries:
                continue
            if (code, nb) not in corr_cache:
                corr_cache[(code, nb)] = lagged_correlation(series, countries[nb], max_lag)
            c = corr_cache[(code, nb)]
            if c and c["r"] >= min_r and c["p_value"] < 0.05:
                lagged.append({"country_code": nb, **c})

        concurrent = concurrent_countries(an, anomalies)
        nb_signals = neighbour_signals(an, anomalies, max_lag)
        persistence = persistence_months(an, anomalies)
        peaks = seasonal_profile(series)
        month = int(period[5:7])
        in_season = month in peaks
        yoy = year_over_year(series, period)
        eu_yoy = year_over_year(eu_series, period) if eu_series is not None else None

        other_values = {}
        for mid, g in others.groupby("measure_id"):
            row = g[(g["country_code"] == code) & (g["period"] == period)]
            val = row["cases"].iloc[0] if not row.empty else None
            label = g["measure_label"].iloc[0] or str(mid)
            other_values[f"{mid} - {label}"] = None if pd.isna(val) else int(val)

        # Interpretation (association, not causation)
        notes, score = [], 0
        if persistence >= cfg.get("persistence_window", 3):
            score += 1
            notes.append(f"Sustained signal: {persistence} consecutive months above the expected level.")
        elif persistence == 1:
            notes.append("First month above the expected level (could be an isolated peak or reporting artefact).")
        if nb_signals:
            score += 1
            nbs = ", ".join(f"{s['country_code']} ({s['period']})" for s in nb_signals)
            notes.append(f"Neighbouring countries had excess cases shortly before or at the same time: {nbs}.")
        if lagged:
            score += 1
            best = max(lagged, key=lambda c: c["r"])
            notes.append(
                f"Historically, cases in {code} move together with {best['country_code']} "
                f"(r={best['r']}, lag {best['lag_months']} month(s)) - consistent with, but not proof of, cross-border transmission."
            )
        if len(concurrent) >= 3:
            score += 1
            notes.append(f"Multi-country event: {len(concurrent)} other countries flagged within one month.")
        if in_season:
            notes.append(f"{MONTH_NAMES[month - 1]} is within this country's usual measles peak "
                         f"({', '.join(MONTH_NAMES[m - 1] for m in peaks)}); the model already expects higher counts.")
        elif peaks:
            score += 1
            notes.append(f"Excess occurs outside the usual peak months ({', '.join(MONTH_NAMES[m - 1] for m in peaks)}).")
        if eu_yoy and eu_yoy["change_percent"] is not None and eu_yoy["change_percent"] > 50:
            notes.append(f"The EU/EEA total is also up {eu_yoy['change_percent']}% compared with the same month last year.")

        results.append({
            "country_code": code,
            "period": period,
            "concurrent_countries": concurrent,
            "neighbour_signals": nb_signals,
            "lagged_correlations": lagged,
            "persistence_months": persistence,
            "peak_months": peaks,
            "in_peak_season": in_season,
            "year_over_year": yoy,
            "eu_year_over_year": eu_yoy,
            "other_measures": other_values,
            "context_score": score,
            "interpretation": notes,
        })
    return results


def run_correlation(state: SurveillanceState, settings: dict | None = None) -> dict:
    settings = settings or get_settings()
    cfg = settings["agents"]["causal_correlator"]
    data = from_records(state.get("normalized_data", []))
    as_of = state.get("as_of") or settings["agents"]["anomaly_detector"].get("as_of")
    correlations = correlate(
        state.get("anomalies", []), data, primary_measure_id(settings), cfg, as_of
    )
    return {"correlations": correlations, "status": "correlation_completed"}


def causal_correlator_agent(state: SurveillanceState) -> dict:
    """LangGraph node."""
    return run_correlation(state)
