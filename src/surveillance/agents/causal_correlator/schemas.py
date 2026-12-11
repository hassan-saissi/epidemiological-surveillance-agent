from typing import TypedDict


class NeighbourSignal(TypedDict):
    country_code: str
    period: str
    lag_months: int       # months between the neighbour's anomaly and this one
    observed: int


class LaggedCorrelation(TypedDict):
    country_code: str     # neighbour
    lag_months: int       # >0: neighbour's curve moves before this country's
    r: float
    p_value: float
    n: int


class CorrelationRecord(TypedDict):
    country_code: str
    period: str
    concurrent_countries: list[str]
    neighbour_signals: list[NeighbourSignal]
    lagged_correlations: list[LaggedCorrelation]
    persistence_months: int
    peak_months: list[int]
    in_peak_season: bool
    year_over_year: dict | None
    eu_year_over_year: dict | None
    other_measures: dict[str, int | None]
    context_score: int     # number of supporting contextual signals (0-5)
    interpretation: list[str]
