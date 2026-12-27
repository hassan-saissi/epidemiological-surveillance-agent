"""Altair charts used by the dashboard (pure functions: DataFrame in, chart out)."""

from __future__ import annotations

import altair as alt
import pandas as pd

SEVERITY_COLORS = {"high": "#d62728", "medium": "#ff7f0e", "low": "#e6b800"}


def observed_vs_expected(obs: pd.DataFrame, baseline: pd.DataFrame | None,
                         title: str = "") -> alt.Chart:
    """
    Observed cases (line) against the model's expected value (dashed line) and its
    alert threshold (red area = zone considered normal, above = anomaly).

    obs:      columns period, cases
    baseline: columns period, expected, upper (only for the evaluated months)
    """
    obs = obs.copy()
    x = alt.X("period:O", title="Month", axis=alt.Axis(labelAngle=-90, labelOverlap="parity"))
    layers = []

    if baseline is not None and not baseline.empty:
        b = baseline[["period", "expected", "upper"]].copy()
        b["zero"] = 0.0
        layers.append(
            alt.Chart(b).mark_area(opacity=0.18, color="#2ca02c").encode(
                x=x, y=alt.Y("zero:Q"), y2="upper:Q",
                tooltip=[alt.Tooltip("period:O", title="Month"),
                         alt.Tooltip("upper:Q", title="Alert threshold", format=".0f")],
            )
        )
        layers.append(
            alt.Chart(b).mark_line(strokeDash=[5, 3], color="#2ca02c").encode(
                x=x, y=alt.Y("expected:Q", title="Cases"),
                tooltip=[alt.Tooltip("expected:Q", title="Expected", format=".1f")],
            )
        )

    layers.append(
        alt.Chart(obs).mark_line(color="#1f77b4", point=True).encode(
            x=x, y=alt.Y("cases:Q", title="Cases"),
            tooltip=[alt.Tooltip("period:O", title="Month"),
                     alt.Tooltip("cases:Q", title="Observed")],
        )
    )

    if baseline is not None and not baseline.empty:
        flagged = obs.merge(baseline[["period", "upper"]], on="period")
        flagged = flagged[flagged["cases"] > flagged["upper"]]
        if not flagged.empty:
            layers.append(
                alt.Chart(flagged).mark_point(color="#d62728", size=90, filled=True).encode(
                    x=x, y="cases:Q",
                    tooltip=[alt.Tooltip("period:O", title="Anomalous month"),
                             alt.Tooltip("cases:Q", title="Observed"),
                             alt.Tooltip("upper:Q", title="Threshold", format=".0f")],
                )
            )

    return alt.layer(*layers).properties(height=300, title=title).interactive(bind_y=False)


def country_month_heatmap(obs: pd.DataFrame, flagged: set[tuple[str, str]],
                          months: int = 36) -> alt.Chart:
    """
    Countries x months heatmap of reported cases (symlog colour scale).
    Red outlines mark the country-months flagged as anomalies.

    obs: columns country, country_code, period, cases (countries only, no EU total)
    flagged: set of (country_code, period)
    """
    periods = sorted(obs["period"].unique())[-months:]
    data = obs[obs["period"].isin(periods)].dropna(subset=["cases"]).copy()
    order = (data.groupby("country")["cases"].sum().sort_values(ascending=False).index.tolist())

    base = alt.Chart(data).encode(
        x=alt.X("period:O", title="Month", sort=periods,
                axis=alt.Axis(labelAngle=-90, labelOverlap="parity")),
        y=alt.Y("country:N", title=None, sort=order, axis=alt.Axis(labelOverlap=False)),
    )
    heat = base.mark_rect().encode(
        color=alt.Color("cases:Q", title="Cases",
                        scale=alt.Scale(type="symlog", scheme="oranges")),
        tooltip=[alt.Tooltip("country:N", title="Country"),
                 alt.Tooltip("period:O", title="Month"),
                 alt.Tooltip("cases:Q", title="Cases")],
    )
    marks = pd.DataFrame(
        [r for r in data.to_dict("records") if (r["country_code"], r["period"]) in flagged]
    )
    layers = [heat]
    if not marks.empty:
        layers.append(
            alt.Chart(marks).mark_rect(fill=None, stroke="#d62728", strokeWidth=2).encode(
                x=alt.X("period:O", sort=periods), y=alt.Y("country:N", sort=order)
            )
        )
    height = max(200, 18 * len(order))
    return alt.layer(*layers).properties(height=height)


def alert_ranking(alerts: list[dict]) -> alt.Chart:
    """Horizontal bars: total excess cases per alerted country, coloured by severity."""
    rows = []
    for a in alerts:
        p = a["payload"]
        rows.append({
            "country": a["country"],
            "excess_cases": round(sum(max(e["excess_cases"], 0) for e in p["evidence"])),
            "months": len(p["periods"]),
            "severity": a["severity"],
            "priority": a["priority_score"],
        })
    df = pd.DataFrame(rows)
    return alt.Chart(df).mark_bar().encode(
        y=alt.Y("country:N", sort="-x", title=None),
        x=alt.X("excess_cases:Q", title="Cases above the expected level (all flagged months)"),
        color=alt.Color("severity:N", title="Severity",
                        scale=alt.Scale(domain=list(SEVERITY_COLORS),
                                        range=list(SEVERITY_COLORS.values()))),
        tooltip=["country:N", "excess_cases:Q", "months:Q", "severity:N",
                 alt.Tooltip("priority:Q", title="Priority score")],
    ).properties(height=max(120, 34 * len(df)))


def eu_trend(eu: pd.DataFrame, months: int = 60) -> alt.Chart:
    """EU/EEA total of reported cases per month, last `months` months."""
    data = eu.dropna(subset=["cases"]).sort_values("period").tail(months)
    return alt.Chart(data).mark_area(line=True, opacity=0.35, color="#1f77b4").encode(
        x=alt.X("period:O", title="Month", axis=alt.Axis(labelAngle=-90, labelOverlap="parity")),
        y=alt.Y("cases:Q", title="EU/EEA cases"),
        tooltip=[alt.Tooltip("period:O", title="Month"), alt.Tooltip("cases:Q", title="Cases")],
    ).properties(height=220)
