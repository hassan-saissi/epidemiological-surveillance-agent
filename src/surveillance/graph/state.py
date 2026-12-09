from typing import Any, TypedDict


class SurveillanceState(TypedDict, total=False):
    """
    Shared state exchanged between the four agents.
    """

    # General information
    run_id: str

    # Agent 1: Data collection
    raw_data: list[dict[str, Any]]
    normalized_data: list[dict[str, Any]]

    # Agent 2: Anomaly detection
    anomalies: list[dict[str, Any]]

    # Agent 3: Contextual correlation
    correlations: list[dict[str, Any]]

    # Agent 4: Alert generation
    alert: dict[str, Any]

    # Workflow information
    status: str
    errors: list[str]
