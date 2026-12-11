from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class RunRequest(BaseModel):
    source_mode: Literal["local", "api"] = "local"
    as_of: str | None = Field(None, pattern=r"^\d{4}-\d{2}$", examples=["2019-06"])
    country_codes: list[str] | None = None
    save: bool = True


class RunResponse(BaseModel):
    run_id: str
    status: str
    report: dict[str, Any]
    alerts: list[dict[str, Any]]


class ReviewRequest(BaseModel):
    status: Literal["confirmed", "dismissed", "pending_human_review"]
    reviewer: str | None = None
    note: str | None = None


class HealthResponse(BaseModel):
    status: str = "ok"
    disease: str
    source: str
