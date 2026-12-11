"""Read/write functions used by the CLI, the API and the dashboard."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, desc, insert, select, update
from sqlalchemy.engine import Engine

from surveillance.database.connection import (
    alerts,
    anomalies,
    get_engine,
    observations,
    runs,
)

OBSERVATION_COLUMNS = [c.name for c in observations.columns if c.name != "id"]
ANOMALY_COLUMNS = [c.name for c in anomalies.columns if c.name not in ("id", "run_id")]


def _rows(result) -> list[dict[str, Any]]:
    return [dict(r._mapping) for r in result]


# --- writing ---------------------------------------------------------------
def save_observations(records: list[dict], engine: Engine | None = None) -> int:
    """Replace the stored observations of the measures present in `records`."""
    if not records:
        return 0
    engine = engine or get_engine()
    measure_ids = {r["measure_id"] for r in records}
    rows = [{k: r.get(k) for k in OBSERVATION_COLUMNS} for r in records]
    with engine.begin() as conn:
        conn.execute(delete(observations).where(observations.c.measure_id.in_(measure_ids)))
        conn.execute(insert(observations), rows)
    return len(rows)


def save_run(state: dict, engine: Engine | None = None) -> str:
    """Store one workflow result: run, anomalies, alerts (and observations)."""
    engine = engine or get_engine()
    run_id = state["run_id"]
    report = state.get("report", {})
    with engine.begin() as conn:
        conn.execute(insert(runs).values(
            run_id=run_id,
            started_at=state.get("started_at"),
            status=state.get("status"),
            as_of=report.get("as_of"),
            source_mode=state.get("source_mode"),
            report=report,
            detection_summary=state.get("detection_summary", {}),
            data_quality=state.get("data_quality", {}),
            baselines=state.get("baselines", []),
            errors=state.get("errors", []),
        ))
        if state.get("anomalies"):
            conn.execute(insert(anomalies), [
                {"run_id": run_id, **{k: a.get(k) for k in ANOMALY_COLUMNS}}
                for a in state["anomalies"]
            ])
        if state.get("alerts"):
            conn.execute(insert(alerts), [
                {
                    "alert_id": a["alert_id"], "run_id": run_id,
                    "created_at": a["created_at"], "country_code": a["country_code"],
                    "country": a["country"], "severity": a["severity"],
                    "priority_score": a["priority_score"],
                    "latest_period": a["latest_period"], "title": a["title"],
                    "summary": a["summary"], "status": a["status"], "payload": a,
                }
                for a in state["alerts"]
            ])
    save_observations(state.get("normalized_data", []), engine)
    return run_id


def review_alert(alert_id: str, status: str, reviewer: str | None = None,
                 note: str | None = None, engine: Engine | None = None) -> dict | None:
    """Human-in-the-loop decision: confirmed | dismissed | pending_human_review."""
    engine = engine or get_engine()
    with engine.begin() as conn:
        conn.execute(update(alerts).where(alerts.c.alert_id == alert_id)
                     .values(status=status, reviewer=reviewer, review_note=note))
    return get_alert(alert_id, engine)


# --- reading ---------------------------------------------------------------
def list_runs(limit: int = 20, engine: Engine | None = None) -> list[dict]:
    engine = engine or get_engine()
    q = (select(runs.c.run_id, runs.c.started_at, runs.c.status, runs.c.as_of,
                runs.c.source_mode, runs.c.report)
         .order_by(desc(runs.c.finished_at), desc(runs.c.started_at)).limit(limit))
    with engine.connect() as conn:
        return _rows(conn.execute(q))


def get_run(run_id: str | None = None, engine: Engine | None = None) -> dict | None:
    """A run by id, or the latest run."""
    engine = engine or get_engine()
    q = select(runs)
    q = q.where(runs.c.run_id == run_id) if run_id else q.order_by(
        desc(runs.c.finished_at), desc(runs.c.started_at)).limit(1)
    with engine.connect() as conn:
        rows = _rows(conn.execute(q))
    return rows[0] if rows else None


def list_alerts(run_id: str | None = None, severity: str | None = None,
                status: str | None = None, engine: Engine | None = None) -> list[dict]:
    engine = engine or get_engine()
    if run_id is None:
        latest = get_run(engine=engine)
        if latest is None:
            return []
        run_id = latest["run_id"]
    q = select(alerts).where(alerts.c.run_id == run_id)
    if severity:
        q = q.where(alerts.c.severity == severity)
    if status:
        q = q.where(alerts.c.status == status)
    with engine.connect() as conn:
        rows = _rows(conn.execute(q.order_by(desc(alerts.c.priority_score))))
    for r in rows:  # payload status is the original one; the column is authoritative
        r["payload"] = {**(r["payload"] or {}), "status": r["status"]}
    return rows


def get_alert(alert_id: str, engine: Engine | None = None) -> dict | None:
    engine = engine or get_engine()
    with engine.connect() as conn:
        rows = _rows(conn.execute(select(alerts).where(alerts.c.alert_id == alert_id)))
    return rows[0] if rows else None


def get_observations(country_code: str | None = None, measure_id: int | None = None,
                     start: str | None = None, end: str | None = None,
                     engine: Engine | None = None) -> list[dict]:
    engine = engine or get_engine()
    q = select(observations)
    if country_code:
        q = q.where(observations.c.country_code == country_code.upper())
    if measure_id:
        q = q.where(observations.c.measure_id == measure_id)
    if start:
        q = q.where(observations.c.period >= start)
    if end:
        q = q.where(observations.c.period <= end)
    with engine.connect() as conn:
        return _rows(conn.execute(q.order_by(observations.c.country_code, observations.c.period)))
