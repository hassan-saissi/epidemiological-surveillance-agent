"""
Expected-value models used by the anomaly detector.

Both functions take the full history of one country (monthly series) and the list of
periods to evaluate, and return, for each evaluated period, an expected value and an
upper threshold. A period is anomalous when the observed count is above the upper
threshold.

* prophet_baseline        - Prophet fitted on the data BEFORE the evaluation window,
                            then forecast over the window (prediction interval).
* historical_limits_baseline
                          - classic surveillance method (Stroup et al., CDC): mean and
                            standard deviation of the same month +/- 1 month over the
                            previous N years.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

for noisy in ("cmdstanpy", "prophet", "prophet.plot"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


def prophet_available() -> bool:
    try:
        import prophet  # noqa: F401
    except Exception:
        return False
    return True


def prophet_baseline(
    history: pd.DataFrame,
    eval_dates: list[pd.Timestamp],
    interval_width: float = 0.95,
    yearly_seasonality: bool = True,
    log_transform: bool = True,
) -> pd.DataFrame:
    """
    history: columns ds (Timestamp), y (float, may contain NaN).
    Returns columns ds, expected, lower, upper for each date in eval_dates.
    """
    from prophet import Prophet

    # cmdstanpy installs its own INFO handler on import: silence it here
    logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
    logging.getLogger("cmdstanpy").disabled = True
    logging.getLogger("prophet").setLevel(logging.WARNING)

    first_eval = min(eval_dates)
    train = history[(history["ds"] < first_eval) & history["y"].notna()].copy()
    if log_transform:
        train["y"] = np.log1p(train["y"])

    model = Prophet(
        interval_width=interval_width,
        yearly_seasonality=yearly_seasonality,
        weekly_seasonality=False,
        daily_seasonality=False,
    )
    model.fit(train[["ds", "y"]])
    fc = model.predict(pd.DataFrame({"ds": sorted(eval_dates)}))

    out = fc[["ds", "yhat", "yhat_lower", "yhat_upper"]].rename(
        columns={"yhat": "expected", "yhat_lower": "lower", "yhat_upper": "upper"}
    )
    if log_transform:
        for c in ("expected", "lower", "upper"):
            out[c] = np.expm1(out[c])
    for c in ("expected", "lower", "upper"):
        out[c] = out[c].clip(lower=0)
    out["history_periods"] = len(train)
    return out


def historical_limits_baseline(
    history: pd.DataFrame,
    eval_dates: list[pd.Timestamp],
    years_back: int = 5,
    z: float = 2.0,
) -> pd.DataFrame:
    """Same month +/- 1 over the previous `years_back` years -> mean + z * sd."""
    series = history.dropna(subset=["y"]).set_index("ds")["y"]
    rows = []
    for d in sorted(eval_dates):
        ref_dates = [
            d - pd.DateOffset(years=k) + pd.DateOffset(months=m)
            for k in range(1, years_back + 1)
            for m in (-1, 0, 1)
        ]
        ref = series.reindex(ref_dates).dropna()
        if len(ref) < 3:
            rows.append({"ds": d, "expected": np.nan, "lower": np.nan,
                         "upper": np.nan, "history_periods": len(ref)})
            continue
        mean, sd = float(ref.mean()), float(ref.std(ddof=1))
        rows.append({
            "ds": d,
            "expected": mean,
            "lower": max(mean - z * sd, 0.0),
            "upper": mean + z * sd,
            "history_periods": len(ref),
        })
    return pd.DataFrame(rows)
