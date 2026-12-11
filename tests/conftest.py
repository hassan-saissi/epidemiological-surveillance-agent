"""
Shared fixtures. Tests never call the live ECDC API and never touch data/raw:
they use the small committed file data/sample/measure_493023.json
(6 countries + EU/EEA total, 2012-01 .. 2021-01).
"""

from __future__ import annotations

import pandas as pd
import pytest

from surveillance.config import PROJECT_ROOT, get_settings

SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"


@pytest.fixture
def settings(tmp_path):
    s = get_settings()
    s["data_source"]["mode"] = "local"
    s["data_source"]["measures"] = [
        {"id": 493023, "label": "Reported confirmed cases", "primary": True}
    ]
    s["paths"]["raw_dir"] = str(SAMPLE_DIR)
    s["paths"]["processed_dir"] = str(tmp_path / "processed")
    s["database"]["url"] = f"sqlite:///{tmp_path / 'test.db'}"
    s["agents"]["anomaly_detector"]["method"] = "historical_limits"  # fast, deterministic
    s["agents"]["alert_writer"]["use_llm"] = False
    return s


def make_observations(
    country: str, values: list[float | None], start: str = "2014-01",
    measure_id: int = 493023, aggregate: bool = False,
) -> list[dict]:
    """Synthetic canonical observations for one country (monthly)."""
    dates = pd.date_range(f"{start}-01", periods=len(values), freq="MS")
    return [
        {
            "source": "ECDC Atlas", "disease": "Measles", "measure_id": measure_id,
            "measure_label": "Reported confirmed cases", "country_code": country,
            "country": country, "is_aggregate": aggregate,
            "period": d.strftime("%Y-%m"), "date": d.strftime("%Y-%m-%d"),
            "time_resolution": "M", "cases": None if v is None else int(v),
            "n_reported": None, "n_missing": None,
        }
        for d, v in zip(dates, values, strict=True)
    ]


@pytest.fixture
def seasonal_values():
    """6 years of a stable seasonal pattern (peak in March-April)."""
    pattern = [4, 6, 10, 10, 6, 4, 3, 2, 2, 3, 3, 4]
    return pattern * 6
