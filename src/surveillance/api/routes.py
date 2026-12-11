"""
FastAPI backend.

Run:  uvicorn surveillance.api.routes:app --reload
Docs: http://127.0.0.1:8000/docs
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query

from surveillance.api.schemas import (
    HealthResponse,
    ReviewRequest,
    RunRequest,
    RunResponse,
)
from surveillance.config import get_settings
from surveillance.database import repositories as repo
from surveillance.graph.workflow import run_workflow

app = FastAPI(
    title="Epidemiological Surveillance Agent",
    description="Measles early-warning system based on the ECDC Surveillance Atlas",
    version="0.2.0",
)


@app.get("/health", response_model=HealthResponse)
def health():
    src = get_settings()["data_source"]
    return HealthResponse(disease=src["disease"], source=src["name"])


@app.post("/runs", response_model=RunResponse)
def create_run(req: RunRequest):
    """Run the four agents once (can take a few seconds with Prophet)."""
    state = run_workflow(
        source_mode=req.source_mode, as_of=req.as_of, country_codes=req.country_codes
    )
    if req.save:
        repo.save_run(state)
    return RunResponse(
        run_id=state["run_id"], status=state["status"],
        report=state.get("report", {}), alerts=state.get("alerts", []),
    )


@app.get("/runs")
def list_runs(limit: int = Query(20, le=200)):
    return repo.list_runs(limit)


@app.get("/runs/latest")
def latest_run():
    run = repo.get_run()
    if run is None:
        raise HTTPException(404, "No run yet: POST /runs first")
    return run


@app.get("/runs/{run_id}")
def get_run(run_id: str):
    run = repo.get_run(run_id)
    if run is None:
        raise HTTPException(404, "Run not found")
    return run


@app.get("/alerts")
def list_alerts(run_id: str | None = None, severity: str | None = None,
                status: str | None = None):
    """Alerts of a run (default: latest run)."""
    return repo.list_alerts(run_id, severity, status)


@app.get("/alerts/{alert_id}")
def get_alert(alert_id: str):
    alert = repo.get_alert(alert_id)
    if alert is None:
        raise HTTPException(404, "Alert not found")
    return alert


@app.patch("/alerts/{alert_id}")
def review_alert(alert_id: str, req: ReviewRequest):
    """Human review: confirm or dismiss an alert."""
    if repo.get_alert(alert_id) is None:
        raise HTTPException(404, "Alert not found")
    return repo.review_alert(alert_id, req.status, req.reviewer, req.note)


@app.get("/observations")
def observations(country_code: str | None = None, measure_id: int | None = None,
                 start: str | None = None, end: str | None = None):
    return repo.get_observations(country_code, measure_id, start, end)
