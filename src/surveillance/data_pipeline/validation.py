"""Step 2: check the ingested table and measure its quality."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

REQUIRED_COLUMNS = ["source", "disease", "measure_id", "geo_code", "time_code", "value"]
TIME_CODE_PATTERN = re.compile(r"^\d{4}(-\d{2})?$")  # 2019 or 2019-03


def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Return (valid_rows, errors). Invalid rows are dropped and reported."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")

    errors: list[str] = []
    bad = pd.Series(False, index=df.index)

    no_geo = df["geo_code"].isna() | (df["geo_code"].astype(str).str.strip() == "")
    bad |= no_geo
    if no_geo.any():
        errors.append(f"{int(no_geo.sum())} rows without geo code")

    bad_time = ~df["time_code"].astype(str).str.match(TIME_CODE_PATTERN)
    bad |= bad_time
    if bad_time.any():
        examples = df.loc[bad_time, "time_code"].astype(str).unique()[:3]
        errors.append(f"{int(bad_time.sum())} rows with invalid time code, e.g. {list(examples)}")

    values = pd.to_numeric(df["value"], errors="coerce")
    negative = values < 0
    bad |= negative
    if negative.any():
        errors.append(f"{int(negative.sum())} rows with negative case counts")

    non_numeric = df["value"].notna() & values.isna()
    bad |= non_numeric
    if non_numeric.any():
        errors.append(f"{int(non_numeric.sum())} rows with non-numeric values")

    dupes = df.duplicated(subset=["measure_id", "geo_code", "time_code"], keep="first")
    bad |= dupes
    if dupes.any():
        errors.append(f"{int(dupes.sum())} duplicated (measure, geo, period) rows")

    return df.loc[~bad].copy(), errors


def quality_report(df: pd.DataFrame, max_missing_ratio: float = 0.2) -> dict[str, Any]:
    """Data-quality summary per measure and per country (used by the alert writer)."""
    if df.empty:
        return {"rows": 0, "countries": {}, "warnings": ["no data"]}

    per_geo = {}
    warnings = []
    for geo, g in df.groupby("country_code"):
        missing_ratio = float(g["cases"].isna().mean())
        per_geo[geo] = {
            "periods": int(len(g)),
            "first_period": str(g["period"].min()),
            "last_period": str(g["period"].max()),
            "missing_values": int(g["cases"].isna().sum()),
            "missing_ratio": round(missing_ratio, 3),
        }
        if missing_ratio > max_missing_ratio:
            warnings.append(f"{geo}: {missing_ratio:.0%} of periods have no value")

    return {
        "rows": int(len(df)),
        "first_period": str(df["period"].min()),
        "last_period": str(df["period"].max()),
        "countries": per_geo,
        "warnings": warnings,
    }
