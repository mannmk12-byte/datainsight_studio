"""
Exploratory data analysis: descriptive statistics, correlation,
distribution, category and time-series feature extraction.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as scistats


def describe(df: pd.DataFrame) -> pd.DataFrame:
    """Rich descriptive statistics for numeric columns."""
    num = df.select_dtypes(include=[np.number])
    rows = []
    for c in num.columns:
        s = num[c].dropna()
        if s.empty:
            continue
        rows.append(
            {
                "column": c,
                "count": int(s.count()),
                "mean": s.mean(),
                "median": s.median(),
                "mode": s.mode().iloc[0] if not s.mode().empty else np.nan,
                "std": s.std(),
                "variance": s.var(),
                "min": s.min(),
                "max": s.max(),
                "skewness": scistats.skew(s) if len(s) > 2 else np.nan,
                "kurtosis": scistats.kurtosis(s) if len(s) > 2 else np.nan,
            }
        )
    return pd.DataFrame(rows)


def correlation(df: pd.DataFrame) -> pd.DataFrame:
    num = df.select_dtypes(include=[np.number])
    if num.shape[1] < 2:
        return pd.DataFrame()
    return num.corr(numeric_only=True)


def top_correlations(df: pd.DataFrame, k: int = 5) -> list[tuple[str, str, float]]:
    corr = correlation(df)
    if corr.empty:
        return []
    pairs = []
    cols = corr.columns
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            v = corr.iloc[i, j]
            if not np.isnan(v):
                pairs.append((cols[i], cols[j], float(v)))
    pairs.sort(key=lambda x: abs(x[2]), reverse=True)
    return pairs[:k]


def detect_datetime_cols(df: pd.DataFrame) -> list[str]:
    found = []
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            found.append(c)
            continue
        if not pd.api.types.is_numeric_dtype(df[c]):
            sample = df[c].dropna().astype("string").head(50)
            if sample.empty:
                continue
            try:
                parsed = pd.to_datetime(sample, errors="coerce")
            except Exception:
                continue
            if parsed.notna().mean() > 0.8:
                found.append(c)
    return found


def category_summary(df: pd.DataFrame, max_cols: int = 6) -> dict[str, pd.Series]:
    out = {}
    obj = df.select_dtypes(include=["object", "string"])
    for c in obj.columns[:max_cols]:
        nun = df[c].nunique()
        if 1 < nun <= 50:
            out[c] = df[c].value_counts().head(10)
    return out


def timeseries(df: pd.DataFrame, date_col: str, value_col: str) -> pd.DataFrame:
    tmp = df[[date_col, value_col]].copy()
    tmp[date_col] = pd.to_datetime(tmp[date_col], errors="coerce")
    tmp = tmp.dropna()
    if tmp.empty:
        return pd.DataFrame()
    grp = tmp.groupby(pd.Grouper(key=date_col, freq="ME"))[value_col].sum().reset_index()
    grp["growth_pct"] = grp[value_col].pct_change() * 100
    return grp
