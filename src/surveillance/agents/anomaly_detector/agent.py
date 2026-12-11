"""
Agent 2 - Anomaly detector.

For each country, compares the reported measles cases of the most recent periods
with an expected value learned from the country's own history (Prophet, or the
historical-limits method as a fallback). A period is flagged when:

    observed > upper threshold   AND   observed >= min_cases
"""

from __future__ import annotations

import logging

import pandas as pd

from surveillance.agents.anomaly_detector.prophet_model import (
    historical_limits_baseline,
    prophet_available,
    prophet_baseline,
)
from surveillance.agents.collector.agent import primary_measure_id
from surveillance.config import get_settings
from surveillance.data_pipeline.normalization import from_records
from surveillance.graph.state import SurveillanceState

logger = logging.getLogger(__name__)


def severity_level(observed: float, upper: float) -> str:
    ratio = observed / upper if upper > 0 else float("inf")
    if ratio >= 2:
        return "high"
    if ratio >= 1.5:
        return "medium"
    return "low"


def _evaluation_dates(series: pd.DataFrame, n_periods: int) -> list[pd.Timestamp]:
    """Last n periods for which the country reported a value."""
    reported = series.dropna(subset=["y"])
    return list(reported["ds"].sort_values().iloc[-n_periods:])


def detect_anomalies(
    data: pd.DataFrame, cfg: dict, as_of: str | None = None
) -> tuple[list[dict], list[dict], dict]:
    """
    data: canonical observations of ONE measure, countries only.
    as_of: "YYYY-MM" -> analyse as if this were the latest available month
           (backtesting on past outbreaks). None = use all data.
    Returns (anomalies, baselines, summary).
    """
    method = cfg.get("method", "prophet")
    if method == "prophet" and not prophet_available():
        logger.warning("Prophet not installed: falling back to historical limits")
        method = "historical_limits"

    n_eval = cfg.get("evaluation_periods", 12)
    min_hist = cfg.get("min_history_periods", 24)
    min_cases = cfg.get("min_cases", 10)

    anomalies, baselines, skipped = [], [], {}

    for code, g in data.groupby("country_code"):
        series = pd.DataFrame({
            "ds": pd.to_datetime(g["date"]),
            "y": pd.to_numeric(g["cases"], errors="coerce").astype(float),
        }).sort_values("ds")
        if as_of:
            series = series[series["ds"] <= pd.Timestamp(f"{as_of}-01")]

        eval_dates = _evaluation_dates(series, n_eval)
        n_history = int(series[series["ds"] < min(eval_dates)]["y"].notna().sum()) if eval_dates else 0
        if not eval_dates or n_history < min_hist:
            skipped[code] = f"only {n_history} historical values (< {min_hist})"
            continue

        try:
            if method == "prophet":
                p = cfg.get("prophet", {})
                base = prophet_baseline(
                    series, eval_dates, p.get("interval_width", 0.95),
                    p.get("yearly_seasonality", True), p.get("log_transform", True),
                )
            else:
                h = cfg.get("historical_limits", {})
                base = historical_limits_baseline(
                    series, eval_dates, h.get("years_back", 5), h.get("z", 2.0)
                )
        except Exception as e:  # one failing country must not stop the run
            skipped[code] = f"model error: {e}"
            continue

        merged = base.merge(series, on="ds", how="left")
        meta = g.iloc[0]
        for row in merged.itertuples(index=False):
            if pd.isna(row.expected):
                continue
            period = row.ds.strftime("%Y-%m")
            observed = None if pd.isna(row.y) else int(row.y)
            baselines.append({
                "country_code": code,
                "period": period,
                "observed": observed,
                "expected": round(float(row.expected), 2),
                "lower": round(float(row.lower), 2),
                "upper": round(float(row.upper), 2),
                "method": method,
            })
            if observed is None or observed < min_cases or observed <= row.upper:
                continue
            anomalies.append({
                "disease": meta["disease"],
                "measure_id": int(meta["measure_id"]),
                "country_code": code,
                "country": meta["country"],
                "period": period,
                "date": row.ds.strftime("%Y-%m-%d"),
                "observed": observed,
                "expected": round(float(row.expected), 2),
                "lower": round(float(row.lower), 2),
                "upper": round(float(row.upper), 2),
                "excess_cases": round(observed - float(row.expected), 2),
                "ratio_to_upper": round(observed / row.upper, 2) if row.upper > 0 else None,
                "method": method,
                "severity": severity_level(observed, float(row.upper)),
                "history_periods": int(row.history_periods),
                "anomaly_type": "excess_cases",
            })

    anomalies.sort(key=lambda a: (a["period"], a["country_code"]))
    summary = {
        "method": method,
        "countries_analysed": int(data["country_code"].nunique()) - len(skipped),
        "countries_skipped": skipped,
        "evaluation_periods": n_eval,
        "as_of": as_of or (max(b["period"] for b in baselines) if baselines else None),
        "anomalies": len(anomalies),
    }
    return anomalies, baselines, summary


def run_detection(state: SurveillanceState, settings: dict | None = None) -> dict:
    settings = settings or get_settings()
    cfg = settings["agents"]["anomaly_detector"]

    data = from_records(state.get("normalized_data", []))
    if data.empty:
        return {"anomalies": [], "baselines": [], "status": "anomaly_detection_skipped"}

    primary = data[
        (data["measure_id"] == primary_measure_id(settings)) & ~data["is_aggregate"].astype(bool)
    ]
    as_of = state.get("as_of") or cfg.get("as_of")
    anomalies, baselines, summary = detect_anomalies(primary, cfg, as_of)
    return {
        "anomalies": anomalies,
        "baselines": baselines,
        "detection_summary": summary,
        "status": "anomaly_detection_completed",
    }


def anomaly_detector_agent(state: SurveillanceState) -> dict:
    """LangGraph node."""
    return run_detection(state)
