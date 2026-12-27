"""Plotly figures for the dashboard (maps and analytics)."""

from __future__ import annotations

import math

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BLUE, RED, GREEN, GREY = "#2563eb", "#dc2626", "#16a34a", "#cbd5e1"
SEVERITY_COLORS = {"high": "#dc2626", "medium": "#f97316", "low": "#eab308", "no alert": "#86efac"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    fig.update_layout(height=height, margin=dict(l=12, r=12, t=30, b=12), template="plotly_white",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#0f172a", size=12))
    return fig


def _europe(fig: go.Figure, height: int) -> go.Figure:
    fig.update_geos(projection_type="mercator", lataxis_range=[34, 71.5],
                    lonaxis_range=[-25, 40], showcountries=True, countrycolor="#ffffff",
                    showland=True, landcolor="#e2e8f0", showocean=True,
                    oceancolor="#f8fafc", showframe=False, showcoastlines=False)
    return _style(fig, height)


def _log_ticks(top: float) -> tuple[list[float], list[str]]:
    values = [v for v in (0, 1, 10, 100, 1000, 10000, 100000) if v == 0 or v <= max(top, 1)]
    return [math.log10(v + 1) for v in values], [f"{v:,}" for v in values]


def map_values(data: pd.DataFrame, column: str, label: str, height: int = 470) -> go.Figure:
    """Choropleth of a positive measure, on a log colour scale."""
    d = data.dropna(subset=["iso3", column]).copy()
    top = float(d[column].max()) if not d.empty else 1.0
    ticks, text = _log_ticks(top)
    fig = go.Figure(go.Choropleth(
        locations=d["iso3"], z=(d[column] + 1).map(math.log10), zmin=0,
        zmax=max(math.log10(top + 1), 0.1), colorscale="YlOrRd", marker_line_color="#ffffff",
        customdata=d[["country", column]], colorbar=dict(title=label, tickvals=ticks, ticktext=text),
        hovertemplate="<b>%{customdata[0]}</b><br>" + label + ": %{customdata[1]:,.1f}<extra></extra>"))
    return _europe(fig, height)


def map_change(data: pd.DataFrame, height: int = 470) -> go.Figure:
    """Diverging map of the change against the previous window (clipped to +/-200 %)."""
    d = data.dropna(subset=["iso3", "change_pct"])
    fig = go.Figure(go.Choropleth(
        locations=d["iso3"], z=d["change_pct"].clip(-200, 200), zmin=-200, zmax=200,
        colorscale="RdBu_r", marker_line_color="#ffffff",
        customdata=d[["country", "change_pct", "cases", "previous"]],
        colorbar=dict(title="Change %"),
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]:+.0f}%<br>"
                      "%{customdata[3]:,.0f} → %{customdata[2]:,.0f} cases<extra></extra>"))
    return _europe(fig, height)


def map_severity(data: pd.DataFrame, height: int = 470) -> go.Figure:
    """data: country, iso3, severity (high / medium / low / no alert)."""
    d = data.dropna(subset=["iso3"])
    fig = px.choropleth(d, locations="iso3", color="severity", hover_name="country",
                        color_discrete_map=SEVERITY_COLORS,
                        category_orders={"severity": list(SEVERITY_COLORS)},
                        hover_data={"iso3": False, "severity": True})
    fig.update_traces(marker_line_color="#ffffff")
    return _europe(fig, height)


def map_years(yearly: pd.DataFrame, column: str, label: str, height: int = 560) -> go.Figure:
    """Animated map: one frame per year, same colour scale for every year."""
    d = yearly.dropna(subset=["iso3", column]).copy()
    d["colour"] = (d[column] + 1).map(math.log10)
    top = float(d[column].max()) if not d.empty else 1.0
    ticks, text = _log_ticks(top)
    fig = px.choropleth(d, locations="iso3", color="colour", animation_frame="year",
                        hover_name="country", color_continuous_scale="YlOrRd",
                        range_color=(0, max(math.log10(top + 1), 0.1)),
                        category_orders={"year": sorted(d["year"].unique())},
                        hover_data={column: ":,.1f", "months": True, "colour": False,
                                    "iso3": False, "year": False},
                        labels={column: label, "months": "Months reported"})
    fig.update_layout(coloraxis_colorbar=dict(title=label, tickvals=ticks, ticktext=text))
    return _europe(fig, height)


def trend(totals: pd.DataFrame, flagged: list[str] | None = None) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(x=totals["period"], y=totals["cases"], name="Monthly cases",
                marker_color="#93c5fd", customdata=totals["reporting"],
                hovertemplate="%{x}: %{y:,.0f} cases (%{customdata} countries)<extra></extra>")
    fig.add_scatter(x=totals["period"], y=totals["rolling_12"], name="12-month average",
                    line=dict(color="#1e3a8a", width=2.5))
    for p in flagged or []:
        fig.add_vline(x=p, line_color=RED, line_width=1, opacity=0.25)
    fig.update_layout(legend=dict(orientation="h", y=1.12), hovermode="x unified")
    fig.update_xaxes(type="category", nticks=12)
    return _style(fig, 320)


def bars(data: pd.DataFrame, column: str, label: str, color: str = BLUE) -> go.Figure:
    d = data.dropna(subset=[column]).nlargest(10, column).iloc[::-1]
    fig = go.Figure(go.Bar(x=d[column], y=d["country"], orientation="h", marker_color=color,
                           hovertemplate="%{y}: %{x:,.1f}<extra></extra>"))
    fig.update_xaxes(title=label, gridcolor="#e2e8f0")
    return _style(fig, max(230, 30 * len(d) + 80))


def season_heatmap(matrix: pd.DataFrame) -> go.Figure:
    z = matrix.apply(lambda col: col.map(lambda v: None if pd.isna(v) else math.log10(v + 1)))
    fig = go.Figure(go.Heatmap(
        z=z.values, x=MONTHS, y=matrix.index, customdata=matrix.values,
        colorscale="YlOrRd", showscale=False, xgap=2, ygap=2,
        hovertemplate="%{x} %{y}: %{customdata:,.0f} cases<extra></extra>"))
    fig.update_yaxes(type="category", autorange="reversed")
    return _style(fig, max(280, 22 * len(matrix) + 80))


def season_profile(matrix: pd.DataFrame) -> go.Figure:
    """Median monthly cases across years (robust to outbreak years)."""
    fig = go.Figure(go.Bar(x=MONTHS, y=matrix.median(axis=0).values, marker_color=BLUE,
                           hovertemplate="%{x}: median %{y:,.0f}<extra></extra>"))
    fig.update_yaxes(title="Median cases", gridcolor="#e2e8f0")
    return _style(fig, 300)


def compare(obs: pd.DataFrame, per_million: dict[str, float] | None, log: bool) -> go.Figure:
    """Monthly curves of the selected countries (gaps where nothing was reported)."""
    fig = go.Figure()
    for code, g in obs.sort_values("period").groupby("country_code"):
        y = g["cases"] / per_million[code] if per_million else g["cases"]
        fig.add_scatter(x=g["period"], y=y, name=g["country"].iloc[0], mode="lines",
                        connectgaps=False)
    fig.update_xaxes(type="category", nticks=12)
    fig.update_yaxes(title="Cases per million" if per_million else "Cases",
                     type="log" if log else "linear", gridcolor="#e2e8f0")
    fig.update_layout(legend=dict(orientation="h", y=1.12), hovermode="x unified")
    return _style(fig, 420)


def growth_vs_burden(summary: pd.DataFrame) -> go.Figure:
    d = summary.dropna(subset=["incidence", "change_pct"]).copy()
    d = d[d["cases"] > 0]
    d["shown"] = d["change_pct"].clip(upper=500)
    fig = px.scatter(d, x="incidence", y="shown", size="cases", text="country_code",
                     hover_name="country", log_x=True, size_max=40,
                     color_discrete_sequence=[BLUE],
                     hover_data={"shown": False, "country_code": False, "cases": True,
                                 "change_pct": ":.0f", "incidence": ":.1f"})
    fig.add_hline(y=0, line_dash="dash", line_color="#64748b")
    fig.update_xaxes(title="Annualised incidence per million (log)", gridcolor="#e2e8f0")
    fig.update_yaxes(title="Change vs previous window (%, capped at 500)", gridcolor="#e2e8f0")
    return _style(fig, 420)


def completeness_heatmap(table: pd.DataFrame) -> go.Figure:
    fig = go.Figure(go.Heatmap(
        z=table.values, x=table.columns, y=table.index, zmin=0, zmax=1, showscale=False,
        colorscale=[[0, "#fca5a5"], [1, "#86efac"]], xgap=1, ygap=1,
        customdata=[["reported" if v else "missing" for v in row] for row in table.values],
        hovertemplate="%{y} %{x}: %{customdata}<extra></extra>"))
    fig.update_xaxes(type="category", nticks=12)
    fig.update_yaxes(autorange="reversed")
    return _style(fig, max(260, 19 * len(table) + 80))
