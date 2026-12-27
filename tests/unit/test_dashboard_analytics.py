import sys

import pandas as pd

from surveillance.config import PROJECT_ROOT

sys.path.insert(0, str(PROJECT_ROOT / "frontend"))
import analytics  # noqa: E402
import figures  # noqa: E402


def _obs():
    rows = []
    for code, name in (("PL", "Poland"), ("EL", "Greece")):
        for i, p in enumerate(analytics.months_back("2020-12", 24)):
            cases = 10 if i < 12 else 20
            if code == "EL" and i == 23:
                cases = None
            rows.append({"country_code": code, "country": name, "period": p, "cases": cases})
    return pd.DataFrame(rows).astype({"cases": float})


def test_summary_compares_equal_windows_only():
    s = analytics.country_summary(_obs(), "2020-12", 12).set_index("country_code")
    assert s.loc["PL", "cases"] == 240 and s.loc["PL", "change_pct"] == 100
    assert pd.isna(s.loc["EL", "change_pct"])  # one month missing: not comparable
    assert s.loc["EL", "iso3"] == "GRC"


def test_missing_is_not_zero():
    obs = _obs()
    obs.loc[obs["period"] == "2020-12", "cases"] = None
    assert pd.isna(analytics.monthly_totals(obs)["cases"].iloc[-1])
    table = analytics.completeness(obs, "2020-12", 12)
    assert (table["2020-12"] == 0).all()


def test_incidence_is_annualised():
    six = analytics.country_summary(_obs(), "2020-12", 6).set_index("country_code")
    year = analytics.country_summary(_obs(), "2020-12", 12).set_index("country_code")
    assert abs(six.loc["PL", "incidence"] - year.loc["PL", "incidence"]) < 1e-9


def test_maps_build():
    summary = analytics.country_summary(_obs(), "2020-12", 12)
    assert list(figures.map_values(summary, "cases", "Cases").data[0].locations) == ["GRC", "POL"]
    assert len(figures.map_years(analytics.yearly_by_country(_obs()), "cases", "Cases").frames) == 2
