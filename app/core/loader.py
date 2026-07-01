"""Data loading + lightweight performance helpers."""
from __future__ import annotations

import io
import re
import pandas as pd


def load_dataframe(name: str, data: bytes) -> pd.DataFrame:
    """Load CSV or XLSX bytes into a DataFrame, with type inference."""
    lower = name.lower()
    if lower.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(data))
    else:
        # robust CSV read
        df = pd.read_csv(io.BytesIO(data), low_memory=False)
    df.columns = [str(c).strip() for c in df.columns]
    return df


# ---- Abbreviation / legend sheet detection for Excel files ----

_LEGEND_KEYWORDS = re.compile(
    r"abbr|legend|glossary|lookup|dictionary|key|shortform|short.?form|"
    r"short.?name|column.?name|variable|metadata|codebook|code.?book",
    re.IGNORECASE,
)


def find_legend_sheet(data: bytes) -> dict[str, str] | None:
    """Scan all sheets of an Excel file for an abbreviation/legend sheet.

    A legend sheet is one whose name matches common keywords (abbreviation,
    legend, glossary, codebook …) AND has exactly two text-like columns that
    look like (short_name → full_name) pairs.

    Returns a {short: full} mapping, or None if no legend sheet is found.
    """
    try:
        xls = pd.ExcelFile(io.BytesIO(data))
    except Exception:
        return None

    for sheet in xls.sheet_names:
        if not _LEGEND_KEYWORDS.search(sheet):
            continue
        try:
            legend_df = xls.parse(sheet)
        except Exception:
            continue
        if legend_df.shape[1] < 2:
            continue
        # Take the first two columns as (abbreviation, full_name)
        legend_df = legend_df.iloc[:, :2].dropna()
        if legend_df.empty:
            continue
        # Both columns should be mostly text
        col_a, col_b = legend_df.columns[0], legend_df.columns[1]
        a_vals = legend_df[col_a].astype(str).str.strip()
        b_vals = legend_df[col_b].astype(str).str.strip()
        mapping = {}
        for short, full in zip(a_vals, b_vals):
            if short and full and short.lower() != full.lower():
                mapping[short] = full
        if mapping:
            return mapping
    return None


def downcast(df: pd.DataFrame) -> pd.DataFrame:
    """Reduce memory for large datasets (helps with 100k+ rows)."""
    out = df.copy()
    for c in out.select_dtypes(include=["int64"]).columns:
        out[c] = pd.to_numeric(out[c], downcast="integer")
    for c in out.select_dtypes(include=["float64"]).columns:
        out[c] = pd.to_numeric(out[c], downcast="float")
    for c in out.select_dtypes(include=["object"]).columns:
        if out[c].nunique() / max(len(out), 1) < 0.5:
            out[c] = out[c].astype("category")
    return out
