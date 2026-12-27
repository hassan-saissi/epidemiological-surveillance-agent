"""
Streamlit dashboard.

    1) start the backend:   surveillance api
    2) start the dashboard: streamlit run frontend/app.py

API_URL can be changed with the API_URL environment variable.
"""

import html
import os
import sys

import pandas as pd
import requests
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))
import analytics  # noqa: E402
import charts  # noqa: E402
import figures  # noqa: E402

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
STATUS_LABEL = {"pending_human_review": "to review", "confirmed": "confirmed",
                "dismissed": "dismissed"}

st.set_page_config(page_title="Measles surveillance - ECDC Atlas", page_icon="🌏",
                   layout="wide")

st.markdown("""<style>
.block-container {padding-top:2.2rem; max-width:1600px;}
section[data-testid="stSidebar"] {background:#0b1f45;}
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label {color:#e6eefc;}
section[data-testid="stSidebar"] input {color:#0f172a;}
section[data-testid="stSidebar"] button p {color:#0f172a;}
section[data-testid="stSidebar"] button[kind="primary"] p {color:#fff;}
[class*="st-key-card"] {background:#fff; border:1px solid #e3eaf6; border-radius:14px;
  padding:14px 16px; box-shadow:0 4px 16px rgba(15,23,42,.05);}
.kpi {background:#fff; border:1px solid #e3eaf6; border-left:5px solid #2563eb;
  border-radius:14px; padding:12px 16px; min-height:112px;}
.kpi .v {font-size:1.9rem; font-weight:700; color:#0f172a; line-height:1.2;}
.kpi .l {font-size:.85rem; color:#475569;} .kpi .s {font-size:.8rem; color:#64748b;}
</style>""", unsafe_allow_html=True)


def api(method: str, path: str, **kwargs):
    r = requests.request(method, f"{API_URL}{path}", timeout=300, **kwargs)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=60, show_spinner="Loading observations...")
def load_observations(measure_id: int, run_id: str) -> pd.DataFrame:
    """All observations of the primary measure (cached per run)."""
    df = pd.DataFrame(api("GET", "/observations", params={"measure_id": measure_id}))
    if not df.empty:
        df["cases"] = pd.to_numeric(df["cases"], errors="coerce")
    return df


def card(key: str, title: str, help_text: str = ""):
    box = st.container(key=f"card_{key}")
    box.markdown(f"#### {title}")
    if help_text:
        box.caption(help_text)
    return box


def show(fig, key: str):
    st.plotly_chart(fig, key=key, theme=None, width="stretch",
                    config={"displaylogo": False})


def kpi(column, label: str, value: str, sub: str = "", color: str = "#2563eb"):
    column.markdown(
        f'<div class="kpi" style="border-left-color:{color}"><div class="l">{html.escape(label)}</div>'
        f'<div class="v">{html.escape(value)}</div><div class="s">{html.escape(sub)}</div></div>',
        unsafe_allow_html=True)


def number(value) -> str:
    return "n/a" if pd.isna(value) else f"{value:,.0f}"


# --- Sidebar -----------------------------------------------------------------
st.sidebar.markdown("## 🌏 Measles watch")
PAGES = ["Overview", "Maps", "Trends & seasons", "Compare countries",
         "Country profile", "Alerts", "Data quality & runs"]
page = st.sidebar.radio("Page", PAGES, key="page", label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.markdown("**New analysis**")
mode = st.sidebar.radio(
    "Data", ["local", "api"],
    help="local = files already in data/raw (fast). "
         "api = download fresh data from the ECDC Atlas first (overwrites data/raw).")
as_of_input = st.sidebar.text_input("Analyse as of (YYYY-MM, empty = latest data)", "")
if st.sidebar.button("Run the agents", type="primary"):
    with st.spinner("Collector → Anomaly detector → Correlator → Alert writer..."):
        try:
            api("POST", "/runs", json={"source_mode": mode, "as_of": as_of_input or None})
            load_observations.clear()
            st.sidebar.success("Run finished")
        except Exception as e:
            st.sidebar.error(f"Run failed: {e}")

# --- Latest run --------------------------------------------------------------
try:
    run = api("GET", "/runs/latest")
    alerts = api("GET", "/alerts", params={"run_id": run["run_id"]})
except Exception:
    st.title("Measles surveillance")
    st.info(f"No run found at {API_URL}. Start the API and click 'Run the agents'.")
    st.stop()

report = run["report"] or {}
baselines = pd.DataFrame(run.get("baselines") or [])
primary_id = (run.get("data_quality") or {}).get("primary_measure_id")
obs = load_observations(primary_id, run["run_id"]) if primary_id else pd.DataFrame()

st.title(page if page != "Overview" else "Measles surveillance in Europe")
st.caption(f"ECDC Surveillance Atlas · analysed up to {report.get('as_of')} · "
           f"run generated {report.get('generated_at')}")
for message in report.get("data_warnings", []) + report.get("errors", []):
    st.warning(message)

if obs.empty:
    st.info("No observations stored for this run.")
    st.stop()
as_of = report.get("as_of") or obs["period"].max()
obs = obs[obs["period"] <= as_of]
countries = obs[~obs["is_aggregate"].astype(bool)]
if countries.empty:
    st.info("No country data up to this month.")
    st.stop()

names = dict(countries[["country_code", "country"]].drop_duplicates().values)
codes = sorted(names, key=names.get)
flagged = {(a["country_code"], p) for a in alerts for p in a["payload"]["periods"]}
severity = {a["country_code"]: a["severity"] for a in alerts}


def window_picker(key: str) -> int:
    return st.radio("Period", [3, 6, 12, 24, 36], index=2, horizontal=True, key=key,
                    format_func=lambda n: f"Last {n} months")


# --- Pages -------------------------------------------------------------------
def page_overview():
    st.subheader(report.get("headline", ""))
    window = window_picker("win_overview")
    summary = analytics.country_summary(countries, as_of, window)
    cases = summary["cases"].sum(min_count=1)
    # compare only countries that reported the same number of months in both windows
    same = summary.dropna(subset=["change_pct"])
    change = (same["cases"].sum() / same["previous"].sum() - 1) * 100 if len(same) else None
    latest = countries[countries["period"] == as_of]["cases"].notna().sum()

    c1, c2, c3, c4, c5 = st.columns(5)
    kpi(c1, f"Cases, last {window} months", number(cases),
        f"{change:+.0f}% vs before ({len(same)} comparable countries)" if change is not None
        else "no comparable earlier data")
    kpi(c2, "Countries with cases", str(int((summary["cases"] > 0).sum())),
        f"out of {len(summary)} in the data")
    kpi(c3, "Countries reporting latest month", f"{latest}/{len(names)}", as_of, "#64748b")
    kpi(c4, "Alerts", str(len(alerts)),
        f"{sum(a['status'] == 'pending_human_review' for a in alerts)} to review", "#f97316")
    kpi(c5, "High severity", str(sum(a["severity"] == "high" for a in alerts)),
        f"{report.get('anomalies', 0)} anomalous country-months", "#dc2626")
    st.write("")

    left, right = st.columns([1.55, 1])
    with left, card("map", "Where", "Grey = no data for this measure. On the alert map, green = no alert."):
        metric = st.radio("Colour by", ["Alert level", "Cases", "Incidence", "Change"],
                          horizontal=True, key="metric_overview")
        if metric == "Alert level":
            levels = summary.assign(severity=summary["country_code"].map(severity).fillna("no alert"))
            show(figures.map_severity(levels), "ov_map")
        elif metric == "Cases":
            show(figures.map_values(summary, "cases", "Cases"), "ov_map")
        elif metric == "Incidence":
            st.caption("Annualised cases per million inhabitants (approximate populations).")
            show(figures.map_values(summary, "incidence", "Per million"), "ov_map")
        else:
            st.caption("Same number of months just before. Countries without comparable data are grey.")
            show(figures.map_change(summary), "ov_map")
    with right, card("top", "Top countries", f"Cases, last {window} months"):
        show(figures.bars(summary, "cases", "Cases"), "ov_top")

    with card("trend", "All countries together", "Red lines mark months with at least one anomaly. "
              "Totals depend on how many countries reported (see hover)."):
        totals = analytics.monthly_totals(countries).tail(120)
        show(figures.trend(totals, sorted({p for _, p in flagged if p >= totals["period"].iloc[0]})),
             "ov_trend")


def page_maps():
    with card("years", "Year by year", "Press play or drag the slider. A year can be partial: "
              "hover to see the months reported."):
        measure = st.radio("Measure", ["Cases", "Incidence per million"], horizontal=True)
        column = "cases" if measure == "Cases" else "incidence"
        st.caption(f"The latest year stops at {as_of}. Incidence uses approximate, "
                   "present-day populations for every year.")
        show(figures.map_years(analytics.yearly_by_country(countries), column, measure), "map_years")

    window = window_picker("win_maps")
    summary = analytics.country_summary(countries, as_of, window)
    left, right = st.columns(2)
    with left, card("inc", "Incidence", "Annualised cases per million."):
        show(figures.map_values(summary, "incidence", "Per million", 420), "map_inc")
    with right, card("chg", "Change", "Against the same number of months just before."):
        show(figures.map_change(summary, 420), "map_chg")


def page_trends():
    selected = st.selectbox("Scope", ["ALL"] + codes,
                            format_func=lambda c: "All countries" if c == "ALL" else names[c])
    data = countries if selected == "ALL" else countries[countries["country_code"] == selected]
    matrix = analytics.year_month_matrix(data)
    with card("t_trend", "Long-term trend"):
        show(figures.trend(analytics.monthly_totals(data)), "tr_trend")
    left, right = st.columns([1.4, 1])
    with left, card("t_heat", "Month by year", "Darker = more cases (log scale). Blank = not reported."):
        show(figures.season_heatmap(matrix), "tr_heat")
    with right, card("t_season", "Seasonal profile", "Median across years."):
        show(figures.season_profile(matrix), "tr_season")
    with card("t_cm", "Countries × months", "Red outlines = months flagged as anomalous."):
        months = st.slider("Months shown", 12, 120, 48, step=12)
        st.altair_chart(charts.country_month_heatmap(countries, flagged, months), width="stretch")


def page_compare():
    by_total = countries.groupby("country_code")["cases"].sum().nlargest(4).index.tolist()
    picked = st.multiselect("Countries", codes, default=by_total, format_func=names.get,
                            max_selections=8)
    c1, c2, c3 = st.columns([2, 1, 1])
    years = c1.slider("Years shown", 1, 27, 6)
    rate = c2.toggle("Per million", value=True)
    log = c3.toggle("Log scale", value=False, help="Months with zero cases are hidden on a log scale.")
    with card("cmp", "Monthly curves"):
        data = countries[countries["country_code"].isin(picked)
                         & countries["period"].isin(analytics.months_back(as_of, years * 12))]
        pops = {c: analytics.GEO[c][1] for c in picked if c in analytics.GEO} if rate else None
        if pops is not None:
            data = data[data["country_code"].isin(pops)]
        if data.empty:
            st.info("Select at least one country.")
        else:
            show(figures.compare(data, pops, log), "cmp_lines")
    window = window_picker("win_cmp")
    summary = analytics.country_summary(countries, as_of, window)
    left, right = st.columns([1.3, 1])
    with left, card("quad", "Growth against burden",
                    "Upper right = high and rising. Bubble size = cases."):
        show(figures.growth_vs_burden(summary), "cmp_scatter")
    with right, card("rank", "Highest incidence", "Annualised, per million."):
        show(figures.bars(summary, "incidence", "Per million", "#f97316"), "cmp_rank")


def observed_chart(code: str, months: int, title: str = ""):
    sel = countries[countries["country_code"] == code].sort_values("period").tail(months)
    base = baselines[baselines["country_code"] == code] if not baselines.empty else None
    st.altair_chart(charts.observed_vs_expected(sel[["period", "cases"]], base, title),
                    width="stretch")
    return sel


def page_country():
    default = alerts[0]["country_code"] if alerts else codes[0]
    code = st.selectbox("Country", codes, format_func=names.get,
                        index=codes.index(default) if default in codes else 0)
    data = countries[countries["country_code"] == code]
    row = analytics.country_summary(data, as_of, 12).iloc[0]
    peak = data.loc[data["cases"].idxmax()] if data["cases"].notna().any() else None
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Cases, last 12 months", number(row["cases"]),
        f"{row['change_pct']:+.0f}% vs previous 12" if pd.notna(row["change_pct"])
        else "change not comparable")
    kpi(c2, "Per million, last 12 months",
        "n/a" if pd.isna(row["incidence"]) else f"{row['incidence']:.1f}", "approximate population")
    kpi(c3, "Worst month", "n/a" if peak is None else number(peak["cases"]),
        "" if peak is None else peak["period"], "#f97316")
    kpi(c4, "Months reported (last 12)", f"{row['reported_months']}/12",
        severity.get(code, "no alert"), "#dc2626" if code in severity else "#16a34a")
    st.write("")
    with card("c_obs", "Observed against expected",
              "Blue = reported · dashed green = expected · green area = normal range · red = anomalies"):
        years = st.slider("Years shown", 1, 27, 5)
        observed_chart(code, years * 12)
    matrix = analytics.year_month_matrix(data)
    left, right = st.columns([1.4, 1])
    with left, card("c_heat", "Month by year"):
        show(figures.season_heatmap(matrix), "c_heat")
    with right, card("c_season", "Seasonal profile"):
        show(figures.season_profile(matrix), "c_season")
    st.download_button("Download this country's data (CSV)",
                       data[["country", "period", "cases"]].to_csv(index=False),
                       f"measles_{code}.csv", "text/csv")


def page_alerts():
    if not alerts:
        st.success("No alert for this run.")
        return
    with card("a_rank", "Which alerts matter most"):
        st.altair_chart(charts.alert_ranking(alerts), width="stretch")
    status_filter = st.multiselect("Status", list(STATUS_LABEL), default=list(STATUS_LABEL),
                                   format_func=STATUS_LABEL.get)
    for a in alerts:
        if a["status"] not in status_filter:
            continue
        p = a["payload"]
        icon = SEVERITY_ICON.get(a["severity"], "")
        with st.expander(f"{icon} {a['title']} — {STATUS_LABEL.get(a['status'], a['status'])}"):
            st.write(p["summary"])
            st.caption(f"Narrative: {p.get('narrative_source', 'template')} · "
                       f"priority score {a['priority_score']}")
            if a["country_code"] in names:
                observed_chart(a["country_code"], 60)
            left, right = st.columns(2)
            left.markdown("**Evidence**")
            left.dataframe(pd.DataFrame(p["evidence"]), hide_index=True)
            right.markdown("**Context (association, not causation)**")
            for note in p["context"].get("interpretation", []):
                right.write("• " + note)
            st.markdown("**Uncertainty**: " + ", ".join(
                [p["uncertainty"]["interval"]] + p["uncertainty"]["notes"]))
            if p["data_quality"].get("notes"):
                st.markdown("**Data quality**: " + " ".join(p["data_quality"]["notes"]))
            if p.get("recommended_actions"):
                st.markdown("**Recommended actions**")
                for action in p["recommended_actions"]:
                    st.write("• " + action)
            reviewer = st.text_input("Reviewer", key=f"rev-{a['alert_id']}")
            note = st.text_input("Note", key=f"note-{a['alert_id']}")
            b1, b2 = st.columns(2)
            for col, status, label in ((b1, "confirmed", "✅ Confirm"),
                                       (b2, "dismissed", "❌ Dismiss")):
                if col.button(label, key=f"{status}-{a['alert_id']}"):
                    api("PATCH", f"/alerts/{a['alert_id']}",
                        json={"status": status, "reviewer": reviewer or None,
                              "note": note or None})
                    st.rerun()


def page_quality():
    months = st.slider("Months shown", 12, 120, 36, step=12)
    table = analytics.completeness(countries, as_of, months)
    c1, c2, c3 = st.columns(3)
    kpi(c1, "Completeness", f"{table.values.mean():.0%}", f"country-months, last {months}")
    kpi(c2, "Countries with gaps", str(int((table.min(axis=1) == 0).sum())),
        f"out of {len(table)}", "#f97316")
    kpi(c3, "Method", str((run.get("detection_summary") or {}).get("method", "n/a")),
        "anomaly detection", "#64748b")
    st.write("")
    with card("q_heat", "Reporting completeness", "Green = reported · red = missing (not zero)."):
        show(figures.completeness_heatmap(table), "q_heat")
    skipped = (run.get("detection_summary") or {}).get("countries_skipped") or {}
    if skipped:
        with card("q_skip", "Countries not analysed"):
            st.dataframe(pd.DataFrame(
                [{"Country": names.get(c, c), "Reason": r} for c, r in skipped.items()]),
                hide_index=True)
    with card("q_runs", "Run history"):
        history = [{"Generated": (r["report"] or {}).get("generated_at"),
                    "Data up to": r["as_of"], "Source": r["source_mode"] or "from settings",
                    "Anomalies": (r["report"] or {}).get("anomalies"),
                    "Alerts": (r["report"] or {}).get("alerts")}
                   for r in api("GET", "/runs", params={"limit": 50})]
        st.dataframe(pd.DataFrame(history), hide_index=True)


dict(zip(PAGES, [page_overview, page_maps, page_trends, page_compare,
                 page_country, page_alerts, page_quality], strict=True))[page]()
