"""LangGraph nodes: thin wrappers that bind each agent to the run settings."""

from __future__ import annotations

import logging
import time
from typing import Callable

from surveillance.agents.alert_writer.agent import write_alerts
from surveillance.agents.anomaly_detector.agent import run_detection
from surveillance.agents.causal_correlator.agent import run_correlation
from surveillance.agents.collector.agent import collect
from surveillance.graph.state import SurveillanceState

logger = logging.getLogger(__name__)

COLLECTOR = "collector"
ANOMALY_DETECTOR = "anomaly_detector"
CAUSAL_CORRELATOR = "causal_correlator"
ALERT_WRITER = "alert_writer"


def _timed(name: str, fn: Callable[[SurveillanceState, dict], dict], settings: dict):
    def node(state: SurveillanceState) -> dict:
        start = time.perf_counter()
        update = fn(state, settings)
        logger.info("%s finished in %.1fs -> %s", name, time.perf_counter() - start,
                    update.get("status"))
        return update
    node.__name__ = name
    return node


def make_nodes(settings: dict) -> dict[str, Callable]:
    return {
        COLLECTOR: _timed(COLLECTOR, collect, settings),
        ANOMALY_DETECTOR: _timed(ANOMALY_DETECTOR, run_detection, settings),
        CAUSAL_CORRELATOR: _timed(CAUSAL_CORRELATOR, run_correlation, settings),
        ALERT_WRITER: _timed(ALERT_WRITER, write_alerts, settings),
    }
