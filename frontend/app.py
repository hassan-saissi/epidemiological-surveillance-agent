"""
Streamlit dashboard.

    1) start the backend:   surveillance api
    2) start the dashboard: streamlit run frontend/app.py

API_URL can be changed with the API_URL environment variable.
"""

import os
import sys

import pandas as pd
import requests
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))
import charts  # noqa: E402

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
STATUS_LABEL = {"pending_human_review": "to review", "confirmed": "confirmed",
                "dismissed": "dismissed"}

st.set_page_config(page_title="Measles surveillance - ECDC Atlas", layout="wide")


def api(method: str, path: str, **kwargs):
    r = requests.request(method, f"{API_URL}{path}", timeout=300, **kwargs)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=60, show_spinner=False)
def load_observations(measure_id: int, run_id: str) -> pd.DataFrame:
    """All observations of the primary measure (cached per run)."""
    df = pd.DataFrame(api("GET", "/observations", params={"measure_id": measure_id}))
    if not df.empty:
        df["cases"] = pd.to_numeric(df["cases"], errors="coerce")
    return df


# --- Sidebar: launch a run -------------------------------------------------
st.sidebar.header("New analysis")
mode = st.sidebar.radio(
    "Data", ["local", "api"],
    help="local = files already in data/raw (fast). "
         "api = download fresh data from the ECDC Atlas first (overwrites data/raw).")
as_of = st.sidebar.text_input("Analyse as of (YYYY-MM, empty = latest data)", "")
if st.sidebar.button("Run the agents", type="primary"):
    with st.spinner("Collector → Anomaly detector → Correlator → Alert writer..."):
        try:
            api("POST", "/runs", json={"source_mode": mode, "as_of": as_of or None})
            load_observations.clear()
            st.sidebar.success("Run finished")
        except Exception as e:
            st.sidebar.error(f"Run failed: {e}")

# --- Latest run --------------------------------------------------------------
try:
    run = api("GET", "/runs/latest")
except Exception:
    st.title("Measles surveillance")
    st.info(f"No run found at {API_URL}. Start the API and click 'Run the agents'.")
    st.stop()

report = run["report"] or {}
alerts = api("GET", "/alerts", params={"run_id": run["run_id"]})
baselines = pd.DataFrame(run.get("baselines") or [])
primary_id = (run.get("data_quality") or {}).get("primary_measure_id")
as_of_used = report.get("as_of")

st.title("Measles surveillance — ECDC Surveillance Atlas")
st.caption(f"Run {run['run_id']} · analysed up to {as_of_used} · {report.get('generated_at')}")
st.subheader(report.get("headline", ""))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Countries analysed", report.get("countries_analysed", 0))
c2.metric("Anomalous country-months", report.get("anomalies", 0))
c3.metric("Alerts", report.get("alerts", 0))
c4.metric("High severity", report.get("alerts_by_severity", {}).get("high", 0))

for w in report.get("data_warnings", []):
    st.warning(w)
for e in report.get("errors", []):
    st.warning(e)

obs = load_observations(primary_id, run["run_id"]) if primary_id else pd.DataFrame()
if not obs.empty and as_of_used:
    obs = obs[obs["period"] <= as_of_used]
countries = obs[~obs["is_aggregate"].astype(bool)] if not obs.empty else obs
eu = obs[obs["is_aggregate"].astype(bool)] if not obs.empty else obs

tab_overview, tab_alerts, tab_explorer = st.tabs(["Overview", "Alerts", "Country explorer"])

# --- Tab 1: Overview ---------------------------------------------------------
with tab_overview:
    if countries.empty:
        st.info("No observations stored yet for this run.")
    else:
        st.markdown("#### Where and when: cases per country and month")
        st.caption("Colour = reported confirmed cases (log scale). "
                   "Red outlines = months flagged as anomalous. Countries sorted by total cases.")
        flagged = {(a["country_code"], p) for a in alerts for p in a["payload"]["periods"]}
        months = st.slider("Months shown", 12, 120, 48, step=12)
        st.altair_chart(charts.country_month_heatmap(countries, flagged, months),
                        width="stretch")

        left, right = st.columns(2)
        with left:
            st.markdown("#### Which alerts matter most")
            if alerts:
                st.altair_chart(charts.alert_ranking(alerts), width="stretch")
            else:
                st.success("No alert for this run.")
        with right:
            st.markdown("#### EU/EEA total (last 5 years)")
            if not eu.empty:
                st.altair_chart(charts.eu_trend(eu), width="stretch")

# --- Tab 2: Alerts -----------------------------------------------------------
with tab_alerts:
    if not alerts:
        st.success("No alert for this run.")
    status_filter = st.multiselect(
        "Status", list(STATUS_LABEL), default=list(STATUS_LABEL),
        format_func=STATUS_LABEL.get) if alerts else []
    for a in alerts:
        if a["status"] not in status_filter:
            continue
        p = a["payload"]
        icon = SEVERITY_ICON.get(a["severity"], "")
        with st.expander(f"{icon} {a['title']} — {STATUS_LABEL.get(a['status'], a['status'])}"):
            st.write(p["summary"])
            st.caption(f"Narrative: {p.get('narrative_source', 'template')} · "
                       f"priority score {a['priority_score']}")

            country_obs = countries[countries["country_code"] == a["country_code"]]
            if not country_obs.empty:
                country_obs = country_obs.sort_values("period").tail(60)
                b = (baselines[baselines["country_code"] == a["country_code"]]
                     if not baselines.empty else None)
                st.altair_chart(
                    charts.observed_vs_expected(country_obs[["period", "cases"]], b),
                    width="stretch")
                st.caption("Blue = reported cases · dashed green = expected · "
                           "green area = normal range (95% interval) · red dots = anomalies")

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

# --- Tab 3: Country explorer -------------------------------------------------
with tab_explorer:
    if countries.empty:
        st.info("No observations stored yet for this run.")
    else:
        names = (countries.drop_duplicates("country_code")
                 .sort_values("country")[["country_code", "country"]])
        default = alerts[0]["country_code"] if alerts else names["country_code"].iloc[0]
        codes = names["country_code"].tolist()
        code = st.selectbox("Country", codes, index=codes.index(default),
                            format_func=lambda c: names.set_index("country_code").loc[c, "country"])
        years = st.slider("Years shown", 1, 27, 5)
        sel = countries[countries["country_code"] == code].sort_values("period").tail(years * 12)
        b = (baselines[baselines["country_code"] == code] if not baselines.empty else None)
        st.altair_chart(
            charts.observed_vs_expected(sel[["period", "cases"]], b,
                                        title=names.set_index("country_code").loc[code, "country"]),
            width="stretch")
        total = int(sel["cases"].sum())
        missing = int(sel["cases"].isna().sum())
        st.caption(f"{total} cases over {len(sel)} months · {missing} month(s) not reported. "
                   "The expected line only exists for the months analysed by the model.")
