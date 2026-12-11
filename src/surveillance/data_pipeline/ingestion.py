"""Step 1: turn raw ECDC Atlas results into a tabular DataFrame (no checks yet)."""

from __future__ import annotations

from typing import Any

import pandas as pd

# Atlas field -> pipeline column
ATLAS_COLUMNS = {
    "dGeoMnemonic": "geo_code",
    "GeoCountry": "geo_country",
    "TimeCode": "time_code",
    "YValue": "value",
    "N": "n_reported",
    "NMissing": "n_missing",
    "MeasureId": "measure_id",
}


def ingest_atlas_results(
    results: list[dict[str, Any]],
    measure_id: int,
    measure_label: str | None = None,
    disease: str = "Measles",
    source: str = "ECDC Atlas",
) -> pd.DataFrame:
    """Keep the useful Atlas fields and add source/disease/measure metadata."""
    df = pd.DataFrame(results)
    for col in ATLAS_COLUMNS:
        if col not in df.columns:
            df[col] = None
    df = df[list(ATLAS_COLUMNS)].rename(columns=ATLAS_COLUMNS)

    # Older responses only fill GeoCountry; newer ones always fill dGeoMnemonic
    df["geo_code"] = df["geo_code"].fillna(df["geo_country"])
    df = df.drop(columns="geo_country")

    df["measure_id"] = df["measure_id"].fillna(measure_id).astype(int)
    df.insert(0, "source", source)
    df.insert(1, "disease", disease)
    df["measure_label"] = measure_label
    return df
