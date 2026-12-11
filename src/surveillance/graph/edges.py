"""Conditional edges: the workflow adapts to what each agent found."""

from __future__ import annotations

from surveillance.graph.nodes import ALERT_WRITER, ANOMALY_DETECTOR, CAUSAL_CORRELATOR
from surveillance.graph.state import SurveillanceState


def after_collection(state: SurveillanceState) -> str:
    """No data -> go straight to the alert writer, which reports the failure."""
    return ANOMALY_DETECTOR if state.get("normalized_data") else ALERT_WRITER


def after_detection(state: SurveillanceState) -> str:
    """No anomaly -> no context to look for."""
    return CAUSAL_CORRELATOR if state.get("anomalies") else ALERT_WRITER
