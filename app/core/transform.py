"""
Data shaping helpers: keep/drop columns, filter rows, and build pivot tables.
All pure-pandas, offline.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FILTER_OPS = ["==", "!=", ">", ">=", "<", "<=",
              "contains", "is one of", "is missing", "not missing"]

# Each unit expressed in seconds — used to convert a numeric time column from
# one unit to another (e.g. age in Days -> Years).
TIME_UNITS = {
    "Seconds": 1.0, "Minutes": 60.0, "Hours": 3600.0, "Days": 86400.0,
    "Weeks": 604800.0, "Months": 2629800.0, "Years": 31557600.0,
}
TIME_LIST = list(TIME_UNITS.keys())


def convert_time(df: pd.DataFrame, col: str, from_unit: str, to_unit: str,
                 new_name: str | None = None) -> pd.DataFrame:
    """Convert a numeric time column from one unit to another."""
    if col not in df.columns or from_unit not in TIME_UNITS or to_unit not in TIME_UNITS:
        return df
    out = df.copy()
    factor = TIME_UNITS[from_unit] / TIME_UNITS[to_unit]
    out[col] = (pd.to_numeric(out[col], errors="coerce") * factor).round(3)
    nm = (new_name or "").strip()
    if nm and nm != col:
        out = out.rename(columns={col: nm})
    return out


def scale_column(df: pd.DataFrame, col: str, factor: float,
                 new_name: str | None = None) -> pd.DataFrame:
    """Multiply a numeric column by a custom factor (e.g. bytes -> MB = /1e6)."""
    if col not in df.columns:
        return df
    out = df.copy()
    out[col] = (pd.to_numeric(out[col], errors="coerce") * float(factor)).round(4)
    nm = (new_name or "").strip()
    if nm and nm != col:
        out = out.rename(columns={col: nm})
    return out


def select_columns(df: pd.DataFrame, keep: list[str]) -> pd.DataFrame:
    keep = [c for c in keep if c in df.columns]
    return df[keep].copy() if keep else df.copy()


def apply_filter(df: pd.DataFrame, col: str, op: str, value: str) -> pd.DataFrame:
    if col not in df.columns:
        return df
    s = df[col]

    if op == "is missing":
        return df[s.isna()]
    if op == "not missing":
        return df[s.notna()]
    if op == "contains":
        return df[s.astype("string").str.contains(str(value), case=False, na=False)]
    if op == "is one of":
        opts = [v.strip() for v in str(value).split(",") if v.strip()]
        return df[s.astype("string").isin(opts)]

    # Comparison operators — numeric if possible, else string compare
    num = pd.to_numeric(s, errors="coerce")
    val_num = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.notna(val_num) and num.notna().any():
        target, v = num, val_num
    else:
        target, v = s.astype("string"), str(value)

    if op == "==":
        return df[target == v]
    if op == "!=":
        return df[target != v]
    if op == ">":
        return df[target > v]
    if op == ">=":
        return df[target >= v]
    if op == "<":
        return df[target < v]
    if op == "<=":
        return df[target <= v]
    return df


def apply_filters(df: pd.DataFrame, filters: list[dict]) -> pd.DataFrame:
    out = df
    for f in filters:
        if f.get("col"):
            out = apply_filter(out, f["col"], f.get("op", "=="), f.get("value", ""))
    return out.reset_index(drop=True)


def pivot(df: pd.DataFrame, index, columns, values, aggfunc="sum") -> pd.DataFrame:
    """Build a pivot/group-by table. `columns` may be None for a simple group-by."""
    index = index if isinstance(index, list) else [index]
    index = [c for c in index if c in df.columns]
    if not index or values not in df.columns:
        return pd.DataFrame()
    pt = pd.pivot_table(
        df, index=index,
        columns=(columns if columns and columns != "None" else None),
        values=values, aggfunc=aggfunc, fill_value=0,
    )
    pt = pt.reset_index()
    # flatten any MultiIndex columns produced by a column split
    pt.columns = [" / ".join(str(p) for p in c if p != "") if isinstance(c, tuple)
                  else str(c) for c in pt.columns]
    return pt
