from typing import TypedDict


class Observation(TypedDict):
    """One normalized ECDC Atlas value: one measure, one country, one period."""

    source: str              # "ECDC Atlas"
    disease: str             # "Measles"
    measure_id: int          # e.g. 493023
    measure_label: str | None
    country_code: str        # ECDC code: FR, DE, EL (Greece), UK, EU_EEA31...
    country: str
    is_aggregate: bool       # True for EU/EEA totals
    period: str              # "2019-03" (monthly) or "2019" (yearly)
    date: str                # first day of the period, ISO format
    time_resolution: str     # "M" or "Y"
    cases: int | None        # None = not reported (different from 0)
    n_reported: int | None   # Atlas "N"
    n_missing: int | None    # Atlas "NMissing"


# Kept for backward compatibility with phase 2 code
EpidemiologicalRecord = Observation
