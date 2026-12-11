"""
Database connection and tables (SQLAlchemy Core).

SQLite by default (zero setup); PostgreSQL when DATABASE_URL is set, e.g.
postgresql+psycopg://surveillance:surveillance@db:5432/surveillance
"""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.engine import Engine

from surveillance.config import get_settings, resolve_path

metadata = MetaData()

runs = Table(
    "runs", metadata,
    Column("run_id", String(36), primary_key=True),
    Column("started_at", String(32)),
    Column("finished_at", DateTime(timezone=True), server_default=func.now()),
    Column("status", String(64)),
    Column("as_of", String(7)),
    Column("source_mode", String(16)),
    Column("report", JSON),
    Column("detection_summary", JSON),
    Column("data_quality", JSON),
    Column("baselines", JSON),
    Column("errors", JSON),
)

observations = Table(
    "observations", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("source", String(32)),
    Column("disease", String(64)),
    Column("measure_id", Integer, index=True),
    Column("measure_label", String(255)),
    Column("country_code", String(16), index=True),
    Column("country", String(64)),
    Column("is_aggregate", Boolean),
    Column("period", String(7), index=True),
    Column("date", String(10)),
    Column("time_resolution", String(1)),
    Column("cases", Integer, nullable=True),
    Column("n_reported", Integer, nullable=True),
    Column("n_missing", Integer, nullable=True),
    UniqueConstraint("measure_id", "country_code", "period", name="uq_observation"),
)

anomalies = Table(
    "anomalies", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("run_id", String(36), index=True),
    Column("country_code", String(16), index=True),
    Column("country", String(64)),
    Column("period", String(7)),
    Column("measure_id", Integer),
    Column("observed", Integer),
    Column("expected", Float),
    Column("lower", Float),
    Column("upper", Float),
    Column("excess_cases", Float),
    Column("severity", String(8)),
    Column("method", String(32)),
)

alerts = Table(
    "alerts", metadata,
    Column("alert_id", String(36), primary_key=True),
    Column("run_id", String(36), index=True),
    Column("created_at", String(32)),
    Column("country_code", String(16), index=True),
    Column("country", String(64)),
    Column("severity", String(8)),
    Column("priority_score", Float),
    Column("latest_period", String(7)),
    Column("title", String(255)),
    Column("summary", Text),
    Column("status", String(32), default="pending_human_review"),
    Column("reviewer", String(128), nullable=True),
    Column("review_note", Text, nullable=True),
    Column("payload", JSON),   # the complete alert
)


@lru_cache(maxsize=4)
def get_engine(url: str | None = None) -> Engine:
    url = url or get_settings().get("database", {}).get("url", "sqlite:///data/surveillance.db")
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        path = resolve_path(url.removeprefix("sqlite:///"))
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{path}"
    engine = create_engine(url, future=True)
    metadata.create_all(engine)
    return engine
