"""Step 3: clean types and separate EU/EEA aggregates from countries."""

from __future__ import annotations

import pandas as pd


def clean(df: pd.DataFrame, aggregate_codes: list[str] | None = None) -> pd.DataFrame:
    df = df.copy()
    df["geo_code"] = df["geo_code"].astype(str).str.strip().str.upper()
    df["time_code"] = df["time_code"].astype(str).str.strip()

    # Missing value stays missing (NaN): "not reported" is not the same as 0 cases
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    for col in ("n_reported", "n_missing"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    aggregates = {c.upper() for c in (aggregate_codes or [])}
    df["is_aggregate"] = df["geo_code"].isin(aggregates) | df["geo_code"].str.startswith("EU")

    return df.sort_values(["measure_id", "geo_code", "time_code"]).reset_index(drop=True)
