from collections import defaultdict
from datetime import date

from surveillance.graph.state import SurveillanceState


# Experimental threshold for the prototype
ANOMALY_THRESHOLD_PERCENT = 30.0


def group_observations(data: list[dict]) -> dict:
    """
    Group observations by disease, country and region.
    """

    groups = defaultdict(list)

    for record in data:
        key = (
            record["disease"],
            record["country_code"],
            record["region"],
        )

        groups[key].append(record)

    return groups


def detect_anomalies(data: list[dict]) -> list[dict]:
    """
    Identify significant increases between consecutive
    observations in each geographical group.
    """

    anomalies = []

    groups = group_observations(data)

    for key, observations in groups.items():

        # Sort observations chronologically
        observations.sort(
            key=lambda item: date.fromisoformat(item["date"])
        )

        # At least two observations are required
        if len(observations) < 2:
            continue

        for previous, current in zip(
            observations,
            observations[1:]
        ):

            previous_cases = previous["cases"]
            current_cases = current["cases"]

            # Avoid division by zero
            if previous_cases <= 0:
                continue

            variation = (
                (current_cases - previous_cases)
                / previous_cases
            ) * 100

            # Detect unusual increases
            if variation >= ANOMALY_THRESHOLD_PERCENT:

                anomalies.append({
                    "disease": current["disease"],
                    "country": current["country"],
                    "country_code": current["country_code"],
                    "region": current["region"],

                    "previous_date": previous["date"],
                    "current_date": current["date"],

                    "previous_cases": previous_cases,
                    "current_cases": current_cases,

                    "variation_percent": round(variation, 2),
                    "threshold_percent": ANOMALY_THRESHOLD_PERCENT,

                    "anomaly_type": "significant_increase",
                })

    return anomalies


def anomaly_detector_agent(
    state: SurveillanceState
) -> dict:
    """
    LangGraph node for epidemiological anomaly detection.
    """

    normalized_data = state.get("normalized_data", [])

    anomalies = detect_anomalies(normalized_data)

    return {
        "anomalies": anomalies,
        "status": "anomaly_detection_completed",
    }

# Understanding the code
# There are three important functions:

# 1. group_observations()

# Groups observations belonging to the same disease, country and region.

# For example, Casablanca's two observations are grouped together, allowing us to compare them.

# 2. detect_anomalies()

# Calculates the percentage variation between consecutive observations and checks whether it exceeds our threshold.

# 3. anomaly_detector_agent()

# This is the actual LangGraph node. It reads normalized_data from the shared state and returns anomalies.

# Notice that Agent 2 does not need to know how Agent 1 collected the data. It only needs the normalized output.
