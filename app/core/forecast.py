"""
Time-series forecasting — trend + optional seasonality, with statistically
honest (widening) prediction intervals and an automatic back-test so the user
can see how accurate the model really is.

Offline: numpy + scipy only. Method:
  * aggregate to the chosen period
  * if there are >= 2 full seasonal cycles, estimate & remove a seasonal pattern
  * fit a linear trend on the de-seasonalised series, then re-add seasonality
  * prediction band uses the OLS interval that GROWS the further out you go
  * back-test: hold out the most recent points, forecast them, measure the error
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as scistats

FREQ = {"Daily": "D", "Weekly": "W", "Monthly": "ME",
        "Quarterly": "QE", "Yearly": "YE"}
# season length (number of periods in one repeating cycle) per frequency
SEASON = {"Daily": 7, "Weekly": 52, "Monthly": 12, "Quarterly": 4, "Yearly": 1}


def _fit_line(x, y):
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)


def _seasonal_indices(resid, S):
    idx = np.array([resid[s::S].mean() if len(resid[s::S]) else 0.0
                    for s in range(S)])
    return idx - idx.mean()          # centre so seasonality nets to zero


def _project(y, S, periods):
    """Return slope, fitted values, future values, and whether seasonality used."""
    n = len(y)
    x = np.arange(n)
    use_season = S > 1 and n >= 2 * S
    if use_season:
        slope, intercept = _fit_line(x, y)
        seas = _seasonal_indices(y - (slope * x + intercept), S)
        deseason = y - seas[x % S]
        slope, intercept = _fit_line(x, deseason)
        fitted = slope * x + intercept + seas[x % S]
        fx = np.arange(n, n + periods)
        fy = slope * fx + intercept + seas[fx % S]
    else:
        slope, intercept = _fit_line(x, y)
        fitted = slope * x + intercept
        fx = np.arange(n, n + periods)
        fy = slope * fx + intercept
    return slope, fitted, fx, fy, use_season


def forecast(df: pd.DataFrame, date_col: str, value_col: str,
             periods: int = 6, freq: str = "Monthly", agg: str = "sum") -> dict | None:
    d = df[[date_col, value_col]].copy()
    d[date_col] = pd.to_datetime(d[date_col], errors="coerce")
    d[value_col] = pd.to_numeric(d[value_col], errors="coerce")
    d = d.dropna()
    if d.empty:
        return None

    rule = FREQ.get(freq, "ME")
    g = (d.groupby(pd.Grouper(key=date_col, freq=rule))[value_col]
         .agg(agg).reset_index().dropna())
    if len(g) < 4:
        return None

    y = g[value_col].to_numpy(dtype=float)
    n = len(y)
    S = SEASON.get(freq, 1)

    slope, fitted, fx, fy, use_season = _project(y, S, periods)

    # --- widening prediction interval (grows with distance from the data) ---
    resid = y - fitted
    dof = max(n - 2, 1)
    sd = float(np.sqrt(np.sum(resid ** 2) / dof))
    x = np.arange(n)
    xbar = x.mean()
    sxx = float(np.sum((x - xbar) ** 2)) or 1.0
    tcrit = float(scistats.t.ppf(0.975, dof))
    se = sd * np.sqrt(1 + 1 / n + (fx - xbar) ** 2 / sxx)
    lower, upper = fy - tcrit * se, fy + tcrit * se

    # --- back-test: hold out the most recent points and measure the error ---
    h = min(periods, max(2, n // 5))
    backtest_mape = backtest_mae = None
    if n - h >= 3:
        y_train = y[:n - h]
        _, _, _, fy_bt, _ = _project(y_train, S, h)
        actual = y[n - h:]
        mask = actual != 0
        if mask.any():
            backtest_mape = float(np.mean(np.abs((actual[mask] - fy_bt[mask])
                                                 / actual[mask])) * 100)
        backtest_mae = float(np.mean(np.abs(actual - fy_bt)))

    future_dates = pd.date_range(g[date_col].iloc[-1], periods=periods + 1,
                                 freq=rule)[1:]
    hist = pd.DataFrame({date_col: g[date_col], value_col: y,
                         "kind": "Actual", "lower": np.nan, "upper": np.nan})
    fut = pd.DataFrame({date_col: future_dates, value_col: fy, "kind": "Forecast",
                        "lower": lower, "upper": upper})
    combined = pd.concat([hist, fut], ignore_index=True)

    proj_change = ((fy[-1] - y[-1]) / abs(y[-1]) * 100) if y[-1] != 0 else None
    return {
        "data": combined,
        "date_col": date_col,
        "value_col": value_col,
        "slope": slope,
        "trend": "rising" if slope > 0 else "falling" if slope < 0 else "flat",
        "periods": periods,
        "freq": freq,
        "seasonal": use_season,
        "season_len": S if use_season else 0,
        "model": ("linear trend + seasonality" if use_season else "linear trend"),
        "hist_avg": float(np.mean(y)),
        "last_actual": float(y[-1]),
        "final_forecast": float(fy[-1]),
        "proj_change_pct": proj_change,
        "backtest_mape": backtest_mape,
        "backtest_mae": backtest_mae,
        "backtest_periods": h if backtest_mape is not None else 0,
    }
