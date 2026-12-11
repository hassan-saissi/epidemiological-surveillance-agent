"""
LangGraph workflow:

    collector --(data?)--> anomaly_detector --(anomalies?)--> causal_correlator --> alert_writer --> END
         \\________________________no data_______________\\___________no anomaly______/
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, StateGraph

from surveillance.config import get_settings
from surveillance.graph.edges import after_collection, after_detection
from surveillance.graph.nodes import (
    ALERT_WRITER,
    ANOMALY_DETECTOR,
    CAUSAL_CORRELATOR,
    COLLECTOR,
    make_nodes,
)
from surveillance.graph.state import SurveillanceState


def build_workflow(settings: dict | None = None):
    settings = settings or get_settings()
    nodes = make_nodes(settings)

    graph = StateGraph(SurveillanceState)
    for name, fn in nodes.items():
        graph.add_node(name, fn)

    graph.set_entry_point(COLLECTOR)
    graph.add_conditional_edges(
        COLLECTOR, after_collection, {ANOMALY_DETECTOR: ANOMALY_DETECTOR, ALERT_WRITER: ALERT_WRITER}
    )
    graph.add_conditional_edges(
        ANOMALY_DETECTOR, after_detection,
        {CAUSAL_CORRELATOR: CAUSAL_CORRELATOR, ALERT_WRITER: ALERT_WRITER},
    )
    graph.add_edge(CAUSAL_CORRELATOR, ALERT_WRITER)
    graph.add_edge(ALERT_WRITER, END)
    return graph.compile()


def run_workflow(settings: dict | None = None, **params: Any) -> SurveillanceState:
    """
    Run the full pipeline once.

    params (all optional): source_mode="local"|"api", raw_dir=..., as_of="2019-06",
    country_codes=["FR", "IT"].
    """
    settings = settings or get_settings()
    initial: SurveillanceState = {
        "run_id": str(uuid.uuid4()),
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "errors": [],
        "status": "started",
        **{k: v for k, v in params.items() if v is not None},
    }
    return build_workflow(settings).invoke(initial)
