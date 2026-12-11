"""Chain ingestion -> validation -> cleaning -> normalization for one measure."""

from __future__ import annotations

from typing import Any

import pandas as pd

from surveillance.data_pipeline.cleaning import clean
from surveillance.data_pipeline.ingestion import ingest_atlas_results
from surveillance.data_pipeline.normalization import normalize
from surveillance.data_pipeline.validation import validate


def prepare_measure(
    results: list[dict[str, Any]],
    measure_id: int,
    measure_label: str | None,
    disease: str,
    source: str,
    aggregate_codes: list[str] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    df = ingest_atlas_results(results, measure_id, measure_label, disease, source)
    df, errors = validate(df)
    df = clean(df, aggregate_codes)
    df = normalize(df)
    return df, [f"measure {measure_id}: {e}" for e in errors]
