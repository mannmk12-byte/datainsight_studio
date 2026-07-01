"""
Data quality analysis engine.

Detects missing values, duplicates, outliers, type issues, inconsistent
categories, empty strings and invalid formats. Pure pandas/numpy — no network.
"""
from __future__ import annotations

import re
import numpy as np
import pandas as pd


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _numeric_cols(df: pd.DataFrame) -> list[str]:
    return df.select_dtypes(include=[np.number]).columns.tolist()


def _object_cols(df: pd.DataFrame) -> list[str]:
    return df.select_dtypes(include=["object", "string"]).columns.tolist()


def missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Per-column missing-value counts and percentages."""
    total = len(df)
    miss = df.isna().sum()
    out = pd.DataFrame(
        {
            "column": miss.index,
            "missing": miss.values,
            "pct": (miss.values / total * 100) if total else np.zeros(len(miss)),
        }
    )
    return out[out["missing"] > 0].sort_values("missing", ascending=False).reset_index(drop=True)


def duplicate_rows(df: pd.DataFrame) -> int:
    return int(df.duplicated().sum())


def empty_strings(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in _object_cols(df):
        col = df[c].astype("string")
        n = int((col.str.strip() == "").sum())
        if n:
            rows.append({"column": c, "empty_strings": n})
    return pd.DataFrame(rows)


def outliers_iqr(df: pd.DataFrame) -> pd.DataFrame:
    """Count outliers per numeric column using the 1.5*IQR rule."""
    rows = []
    for c in _numeric_cols(df):
        s = df[c].dropna()
        if s.empty:
            continue
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        n = int(((s < lo) | (s > hi)).sum())
        if n:
            rows.append({"column": c, "outliers": n, "lower": lo, "upper": hi})
    return pd.DataFrame(rows)


def type_issues(df: pd.DataFrame) -> pd.DataFrame:
    """Object columns that look mostly numeric (likely mistyped)."""
    rows = []
    for c in _object_cols(df):
        s = df[c].dropna().astype("string")
        if s.empty:
            continue
        coerced = pd.to_numeric(s, errors="coerce")
        frac = coerced.notna().mean()
        if 0.8 <= frac < 1.0:
            rows.append({"column": c, "numeric_like_pct": round(frac * 100, 1)})
    return pd.DataFrame(rows)


def inconsistent_categories(df: pd.DataFrame) -> pd.DataFrame:
    """Categories that collapse when normalised (case/whitespace)."""
    rows = []
    for c in _object_cols(df):
        s = df[c].dropna().astype("string")
        if s.empty:
            continue
        raw = s.nunique()
        norm = s.str.strip().str.lower().nunique()
        if norm < raw:
            rows.append({"column": c, "raw_categories": raw, "normalized": norm})
    return pd.DataFrame(rows)


def invalid_formats(df: pd.DataFrame) -> pd.DataFrame:
    """Columns that appear to hold emails but contain malformed entries."""
    rows = []
    for c in _object_cols(df):
        if "email" not in c.lower() and "mail" not in c.lower():
            continue
        s = df[c].dropna().astype("string")
        if s.empty:
            continue
        bad = int((~s.str.match(EMAIL_RE)).sum())
        if bad:
            rows.append({"column": c, "invalid_emails": bad})
    return pd.DataFrame(rows)


def health_score(df: pd.DataFrame) -> dict:
    """
    Compute a 0-100 dataset health score and a severity-tagged issue list.
    Score starts at 100 and is penalised proportionally by issue prevalence.
    """
    total_cells = df.size or 1
    rows = len(df) or 1

    miss = int(df.isna().sum().sum())
    dups = duplicate_rows(df)
    out_df = outliers_iqr(df)
    outs = int(out_df["outliers"].sum()) if not out_df.empty else 0
    empties = empty_strings(df)
    empty_n = int(empties["empty_strings"].sum()) if not empties.empty else 0

    miss_pen = (miss / total_cells) * 40
    dup_pen = (dups / rows) * 25
    out_pen = (outs / (rows * max(len(_numeric_cols(df)), 1))) * 20
    empty_pen = (empty_n / total_cells) * 15

    score = max(0.0, 100.0 - (miss_pen + dup_pen + out_pen + empty_pen))

    def sev(p):
        return "Critical" if p >= 15 else "Warning" if p >= 5 else "Good"

    issues = [
        {"issue": "Missing Values", "count": miss,
         "pct": round(miss / total_cells * 100, 2), "severity": sev(miss / total_cells * 100)},
        {"issue": "Duplicate Rows", "count": dups,
         "pct": round(dups / rows * 100, 2), "severity": sev(dups / rows * 100)},
        {"issue": "Outliers", "count": outs,
         "pct": round(outs / rows * 100, 2), "severity": sev(outs / rows * 100)},
        {"issue": "Empty Strings", "count": empty_n,
         "pct": round(empty_n / total_cells * 100, 2), "severity": sev(empty_n / total_cells * 100)},
    ]
    return {"score": round(score, 1), "issues": issues}


def full_report(df: pd.DataFrame) -> dict:
    """Aggregate every quality check into one dict for the UI/report layers."""
    h = health_score(df)
    return {
        "rows": len(df),
        "cols": df.shape[1],
        "missing_total": int(df.isna().sum().sum()),
        "duplicates": duplicate_rows(df),
        "outliers_total": int(outliers_iqr(df)["outliers"].sum()) if not outliers_iqr(df).empty else 0,
        "health": h,
        "missing_table": missing_values(df),
        "outliers_table": outliers_iqr(df),
        "empty_table": empty_strings(df),
        "type_issues": type_issues(df),
        "inconsistent": inconsistent_categories(df),
        "invalid_formats": invalid_formats(df),
    }
