"""
Streamlit dashboard (phase 6 prototype).

    1) start the backend:   surveillance api
    2) start the dashboard: streamlit run frontend/app.py

API_URL can be changed with the API_URL environment variable.
"""

import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}

st.set_page_config(page_title="Measles surveillance - ECDC Atlas", layout="wide")


def api(method: str, path: str, **kwargs):
    r = requests.request(method, f"{API_URL}{path}", timeout=300, **kwargs)
    r.raise_for_status()
    return r.json()


# --- Sidebar: launch a run -------------------------------------------------
st.sidebar.header("New analysis")
mode = st.sidebar.radio("Data", ["local", "api"],
                        help="local = files in data/raw, api = download fresh data first")
as_of = st.sidebar.text_input("Analyse as of (YYYY-MM, empty = latest data)", "")
if st.sidebar.button("Run the agents", type="primary"):
    with st.spinner("Collector → Anomaly detector → Correlator → Alert writer..."):
        body = {"source_mode": mode, "as_of": as_of or None}
        try:
            api("POST", "/runs", json=body)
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
st.title("Measles surveillance — ECDC Surveillance Atlas")
st.caption(f"Run {run['run_id']} · analysed up to {report.get('as_of')} · "
           f"{report.get('generated_at')}")
st.subheader(report.get("headline", ""))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Countries analysed", report.get("countries_analysed", 0))
c2.metric("Anomalous country-months", report.get("anomalies", 0))
c3.metric("Alerts", report.get("alerts", 0))
c4.metric("High severity", report.get("alerts_by_severity", {}).get("high", 0))

for w in report.get("data_warnings", []):
    st.warning(w)

# --- Alerts --------------------------------------------------------------------
alerts = api("GET", "/alerts", params={"run_id": run["run_id"]})
baselines = pd.DataFrame(run.get("baselines") or [])

for a in alerts:
    p = a["payload"]
    icon = SEVERITY_ICON.get(a["severity"], "")
    with st.expander(f"{icon} {a['title']} — status: {a['status']}", expanded=False):
        st.write(p["summary"])

        obs = pd.DataFrame(api("GET", "/observations",
                               params={"country_code": a["country_code"],
                                       "measure_id": p["source"]["measure_id"]}))
        if not obs.empty:
            obs = obs[obs["period"] <= (report.get("as_of") or obs["period"].max())].tail(48)
            chart = obs.set_index("period")[["cases"]].rename(columns={"cases": "observed"})
            if not baselines.empty:
                b = baselines[baselines["country_code"] == a["country_code"]].set_index("period")
                chart = chart.join(b[["expected", "upper"]], how="left")
            st.line_chart(chart)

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
        for col, status, label in ((b1, "confirmed", "✅ Confirm"), (b2, "dismissed", "❌ Dismiss")):
            if col.button(label, key=f"{status}-{a['alert_id']}"):
                api("PATCH", f"/alerts/{a['alert_id']}",
                    json={"status": status, "reviewer": reviewer or None, "note": note or None})
                st.rerun()

if not alerts:
    st.success("No alert for this run.")
