"""
Agent 1 - Collector.

Collects measles data from the ECDC Surveillance Atlas (live API or files already
saved in data/raw), runs the data pipeline and writes the normalized observations
into the shared state.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from surveillance.agents.collector.connectors.ecdc_atlas import (
    EcdcAtlasClient,
    LocalAtlasSource,
)
from surveillance.config import get_settings, resolve_path
from surveillance.data_pipeline.normalization import to_records
from surveillance.data_pipeline.pipeline import prepare_measure
from surveillance.data_pipeline.validation import quality_report
from surveillance.graph.state import SurveillanceState

logger = logging.getLogger(__name__)


def collect(state: SurveillanceState, settings: dict | None = None) -> dict:
    settings = settings or get_settings()
    src_cfg = settings["data_source"]
    pipe_cfg = settings.get("pipeline", {})

    mode = state.get("source_mode") or src_cfg.get("mode", "local")
    raw_dir = Path(state.get("raw_dir") or resolve_path(settings["paths"]["raw_dir"]))
    errors = list(state.get("errors", []))

    # 1. Optional download from the live API
    if mode == "api":
        client = EcdcAtlasClient(src_cfg["base_url"], src_cfg.get("timeout_seconds", 180))
        for m in src_cfg["measures"]:
            try:
                path = client.download_measure(
                    m["id"], raw_dir, src_cfg.get("geo_level", 2),
                    src_cfg.get("time_resolution", "M"),
                )
                logger.info("Downloaded measure %s -> %s", m["id"], path)
            except Exception as e:  # keep going with the other measures
                errors.append(f"download measure {m['id']}: {e}")

    # 2. Read raw files and run the pipeline
    source = LocalAtlasSource(raw_dir)
    frames, raw_meta = [], []
    for m in src_cfg["measures"]:
        try:
            results, meta = source.load_measure(m["id"])
        except FileNotFoundError as e:
            errors.append(str(e))
            continue
        label = meta.get("measure_label") or m.get("label")
        df, pipe_errors = prepare_measure(
            results, m["id"], label, src_cfg["disease"], src_cfg["name"],
            pipe_cfg.get("aggregate_geo_codes"),
        )
        errors.extend(pipe_errors)
        frames.append(df)
        raw_meta.append({
            **meta,
            "measure_label": label,
            "primary": bool(m.get("primary")),
            "records": len(results),
            "valid_records": len(df),
        })

    if not frames:
        return {
            "raw_data": raw_meta,
            "normalized_data": [],
            "data_quality": {"rows": 0, "warnings": ["no data collected"]},
            "errors": errors + ["collector: no data collected"],
            "status": "collection_failed",
        }

    data = pd.concat(frames, ignore_index=True)
    if state.get("country_codes"):
        wanted = {c.upper() for c in state["country_codes"]}
        data = data[data["country_code"].isin(wanted) | data["is_aggregate"]]

    # 3. Persist the processed table (useful for notebooks and the dashboard)
    processed_dir = resolve_path(settings["paths"]["processed_dir"])
    processed_dir.mkdir(parents=True, exist_ok=True)
    data.to_csv(processed_dir / "observations.csv", index=False)

    primary_id = primary_measure_id(settings)
    primary = data[(data["measure_id"] == primary_id) & ~data["is_aggregate"]]
    quality = quality_report(primary, pipe_cfg.get("max_missing_ratio_warning", 0.2))
    quality["primary_measure_id"] = primary_id

    return {
        "raw_data": raw_meta,
        "normalized_data": to_records(data),
        "data_quality": quality,
        "errors": errors,
        "status": "collection_completed",
    }


def primary_measure_id(settings: dict) -> int:
    measures = settings["data_source"]["measures"]
    return next((m["id"] for m in measures if m.get("primary")), measures[0]["id"])


def collector_agent(state: SurveillanceState) -> dict:
    """LangGraph node."""
    return collect(state)
