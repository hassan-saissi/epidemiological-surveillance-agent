from typing import TypedDict


class AnomalyRecord(TypedDict):
    disease: str
    measure_id: int
    country_code: str
    country: str
    period: str               # e.g. "2019-03"
    date: str

    observed: int             # reported cases
    expected: float           # model prediction (or historical mean)
    lower: float
    upper: float              # alert threshold
    excess_cases: float       # observed - expected
    ratio_to_upper: float     # observed / upper

    method: str               # "prophet" | "historical_limits"
    severity: str             # "low" | "medium" | "high"
    history_periods: int      # number of past values used
    anomaly_type: str         # "excess_cases"


class BaselinePoint(TypedDict):
    country_code: str
    period: str
    observed: int | None
    expected: float
    lower: float
    upper: float
    method: str
