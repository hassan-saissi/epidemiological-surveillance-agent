"""Pure analytics for the dashboard (DataFrame in, DataFrame out).

A missing value means "not reported" and is never turned into zero.
"""

from __future__ import annotations

import pandas as pd

# ECDC code -> (ISO-3 code used by the map, approximate population in millions).
# The populations are rounded values for orientation: replace them with official
# Eurostat figures before publishing any incidence rate.
GEO = {
    "AT": ("AUT", 9.1), "BE": ("BEL", 11.8), "BG": ("BGR", 6.4), "CY": ("CYP", 0.95),
    "CZ": ("CZE", 10.9), "DE": ("DEU", 83.4), "DK": ("DNK", 5.95), "EE": ("EST", 1.37),
    "EL": ("GRC", 10.4), "ES": ("ESP", 48.3), "FI": ("FIN", 5.6), "FR": ("FRA", 68.2),
    "HR": ("HRV", 3.86), "HU": ("HUN", 9.6), "IE": ("IRL", 5.3), "IS": ("ISL", 0.39),
    "IT": ("ITA", 59.0), "LI": ("LIE", 0.04), "LT": ("LTU", 2.87), "LU": ("LUX", 0.67),
    "LV": ("LVA", 1.87), "MT": ("MLT", 0.56), "NL": ("NLD", 17.9), "NO": ("NOR", 5.55),
    "PL": ("POL", 36.7), "PT": ("PRT", 10.5), "RO": ("ROU", 19.1), "SE": ("SWE", 10.5),
    "SI": ("SVN", 2.12), "SK": ("SVK", 5.4), "UK": ("GBR", 68.0),
}


def months_back(end: str, n: int) -> list[str]:
    """The n monthly periods ending at `end` ('YYYY-MM'), oldest first."""
    return [str(p) for p in pd.period_range(end=end, periods=n, freq="M")]


def total(series: pd.Series) -> float:
    """Sum of reported values; NaN when nothing was reported."""
    return series.sum(min_count=1)


def country_summary(obs: pd.DataFrame, end: str, window: int = 12) -> pd.DataFrame:
    """One row per country: cases in the window, previous window, change, incidence."""
    now = months_back(end, window)
    before = months_back(str(pd.Period(now[0], freq="M") - 1), window)
    rows = []
    for (code, name), g in obs.groupby(["country_code", "country"]):
        cur = g[g["period"].isin(now)]["cases"]
        prev = g[g["period"].isin(before)]["cases"]
        cases, previous = total(cur), total(prev)
        iso3, pop = GEO.get(code, (None, None))
        reported = int(cur.notna().sum())
        # compare only windows with the same number of reported months
        comparable = reported == int(prev.notna().sum()) and previous > 0
        # incidence is annualised so that windows of any length can be compared
        rate = cases / pop * 12 / window if pop and pd.notna(cases) else None
        rows.append({
            "country_code": code, "country": name, "iso3": iso3,
            "cases": cases, "previous": previous,
            "change_pct": (cases / previous - 1) * 100 if comparable else None,
            "incidence": rate, "reported_months": reported,
        })
    out = pd.DataFrame(rows)
    for col in ("cases", "previous", "change_pct", "incidence"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def monthly_totals(obs: pd.DataFrame) -> pd.DataFrame:
    """All countries together: cases and number of reporting countries per month."""
    g = obs.groupby("period")["cases"]
    out = pd.DataFrame({"cases": g.sum(min_count=1), "reporting": g.count()}).reset_index()
    out["rolling_12"] = out["cases"].rolling(12, min_periods=12).mean()
    return out


def yearly_by_country(obs: pd.DataFrame) -> pd.DataFrame:
    """Cases, months reported and annual-equivalent incidence per country and year."""
    data = obs.assign(year=obs["period"].str[:4])
    g = data.groupby(["year", "country_code", "country"])["cases"]
    out = pd.DataFrame({"cases": g.sum(min_count=1), "months": g.count()}).reset_index()
    out["iso3"] = out["country_code"].map(lambda c: GEO.get(c, (None, None))[0])
    pop = out["country_code"].map(lambda c: GEO.get(c, (None, None))[1])
    out["incidence"] = out["cases"] / pop.astype(float)
    return out


def year_month_matrix(obs: pd.DataFrame) -> pd.DataFrame:
    """Rows = years, columns = months 1..12, values = total cases."""
    t = monthly_totals(obs)
    t["year"] = t["period"].str[:4]
    t["month"] = t["period"].str[5:7].astype(int)
    return t.pivot(index="year", columns="month", values="cases").reindex(columns=range(1, 13))


def completeness(obs: pd.DataFrame, end: str, months: int = 36) -> pd.DataFrame:
    """Country x month matrix: 1 = reported, 0 = missing."""
    periods = months_back(end, months)
    table = obs[obs["period"].isin(periods)].pivot_table(
        index="country", columns="period", values="cases", aggfunc="count")
    return table.reindex(columns=periods).fillna(0).clip(upper=1)
