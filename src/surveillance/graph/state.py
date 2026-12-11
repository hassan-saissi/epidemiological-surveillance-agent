from typing import Any, TypedDict


class SurveillanceState(TypedDict, total=False):
    """
    Shared state exchanged between the four agents.

    Every value is JSON-friendly (lists of dicts, str, numbers) so the state can be
    stored, returned by the API and inspected easily.
    """

    # General information
    run_id: str
    started_at: str

    # Optional run parameters (override configs/settings.yaml)
    source_mode: str            # "local" | "api"
    raw_dir: str                # folder with the raw Atlas files
    country_codes: list[str]    # restrict the analysis to these countries
    as_of: str                  # "YYYY-MM": analyse as if this were the latest month

    # Agent 1: Data collection (ECDC Atlas, measles)
    raw_data: list[dict[str, Any]]          # one metadata entry per measure file read
    normalized_data: list[dict[str, Any]]   # canonical observations (all measures)
    data_quality: dict[str, Any]

    # Agent 2: Anomaly detection
    anomalies: list[dict[str, Any]]
    baselines: list[dict[str, Any]]         # expected values for the evaluated periods
    detection_summary: dict[str, Any]

    # Agent 3: Contextual correlation
    correlations: list[dict[str, Any]]

    # Agent 4: Alert generation
    alerts: list[dict[str, Any]]
    report: dict[str, Any]

    # Workflow information
    status: str
    errors: list[str]
