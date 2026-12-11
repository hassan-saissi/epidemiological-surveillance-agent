"""Step 4: produce the canonical observation schema shared by all agents."""

from __future__ import annotations

import pandas as pd

# ECDC uses EL for Greece and UK for the United Kingdom
COUNTRY_NAMES = {
    "AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "CY": "Cyprus",
    "CZ": "Czechia", "DE": "Germany", "DK": "Denmark", "EE": "Estonia",
    "EL": "Greece", "ES": "Spain", "FI": "Finland", "FR": "France",
    "HR": "Croatia", "HU": "Hungary", "IE": "Ireland", "IS": "Iceland",
    "IT": "Italy", "LI": "Liechtenstein", "LT": "Lithuania", "LU": "Luxembourg",
    "LV": "Latvia", "MT": "Malta", "NL": "Netherlands", "NO": "Norway",
    "PL": "Poland", "PT": "Portugal", "RO": "Romania", "SE": "Sweden",
    "SI": "Slovenia", "SK": "Slovakia", "UK": "United Kingdom",
    "EU_EEA31": "EU/EEA (31 countries)", "EU_EEA30": "EU/EEA (30 countries)",
}

CANONICAL_COLUMNS = [
    "source", "disease", "measure_id", "measure_label",
    "country_code", "country", "is_aggregate",
    "period", "date", "time_resolution",
    "cases", "n_reported", "n_missing",
]


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["country_code"] = df["geo_code"]
    df["country"] = df["geo_code"].map(COUNTRY_NAMES).fillna(df["geo_code"])
    df["period"] = df["time_code"]
    df["time_resolution"] = df["period"].str.len().map({7: "M", 4: "Y"})
    df["date"] = pd.to_datetime(
        df["period"].where(df["time_resolution"] == "M", df["period"] + "-01"),
        format="%Y-%m",
    ).dt.strftime("%Y-%m-%d")
    df["cases"] = df["value"].round().astype("Int64")
    return df[CANONICAL_COLUMNS].reset_index(drop=True)


def to_records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> JSON-friendly list of dicts (pd.NA -> None) for the graph state."""
    out = df.astype(object).where(df.notna(), None)
    return out.to_dict(orient="records")


def from_records(records: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(records, columns=CANONICAL_COLUMNS if not records else None)
    if not df.empty:
        df["cases"] = pd.to_numeric(df["cases"], errors="coerce")
    return df
