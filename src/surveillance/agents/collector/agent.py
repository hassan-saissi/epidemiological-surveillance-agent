from datetime import date

from surveillance.agents.collector.connectors.mock_source import (
    fetch_all_sources,
)
from surveillance.graph.state import SurveillanceState


def normalize_record(record: dict) -> dict:
    """
    Validate and normalize one epidemiological record.
    """

    required_fields = [
        "source",
        "disease",
        "country",
        "country_code",
        "region",
        "date",
        "cases",
    ]

    # Check missing fields
    for field in required_fields:
        if field not in record or record[field] is None:
            raise ValueError(f"Missing field: {field}")

    # Normalize text fields
    normalized = {
        key: str(record[key]).strip()
        for key in required_fields
        if key != "cases" and key != "date"
    }

    # Normalize date
    normalized_date = date.fromisoformat(
        str(record["date"])
    )

    # Validate number of cases
    cases = record["cases"]

    if isinstance(cases, bool):
        raise ValueError("Cases must be a non-negative integer")

    if not isinstance(cases, int) or cases < 0:
        raise ValueError("Cases must be a non-negative integer")

    normalized["date"] = normalized_date.isoformat()
    normalized["cases"] = cases

    return normalized


def collector_agent(state: SurveillanceState) -> dict:
    """
    Collect, validate and normalize epidemiological data.

    Returns updates to the shared LangGraph state.
    """

    # 1. Collect simulated data
    raw_data = fetch_all_sources()

    normalized_data = []
    errors = list(state.get("errors", []))

    # 2. Validate and normalize each record
    for index, record in enumerate(raw_data):

        try:
            normalized_record = normalize_record(record)
            normalized_data.append(normalized_record)

        except (ValueError, TypeError) as error:
            errors.append(
                f"Record {index}: {error}"
            )

    # 3. Return updates to shared state
    return {
        "raw_data": raw_data,
        "normalized_data": normalized_data,
        "errors": errors,
        "status": "collection_completed",
    }


