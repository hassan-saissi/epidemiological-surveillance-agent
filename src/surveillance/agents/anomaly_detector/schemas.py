from typing import TypedDict


class AnomalyRecord(TypedDict):
    disease: str
    country: str
    country_code: str
    region: str

    previous_date: str
    current_date: str

    previous_cases: int
    current_cases: int

    variation_percent: float
    threshold_percent: float
    anomaly_type: str
