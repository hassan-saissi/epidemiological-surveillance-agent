from typing import Any, TypedDict


class Alert(TypedDict):
    alert_id: str
    run_id: str | None
    created_at: str
    status: str                  # "pending_human_review"
    disease: str
    country_code: str
    country: str
    severity: str                # low | medium | high
    priority_score: float        # used to rank alerts
    title: str
    periods: list[str]           # anomalous months for this country
    latest_period: str
    summary: str                 # narrative (template or LLM)
    narrative_source: str        # "template" | "llm"
    evidence: list[dict[str, Any]]
    context: dict[str, Any]
    uncertainty: dict[str, Any]
    data_quality: dict[str, Any]
    recommended_actions: list[str]
    source: dict[str, Any]


class RunReport(TypedDict):
    run_id: str | None
    generated_at: str
    disease: str
    source: str
    as_of: str | None
    countries_analysed: int
    anomalies: int
    alerts: int
    alerts_by_severity: dict[str, int]
    data_warnings: list[str]
    human_review_required: bool
    headline: str
