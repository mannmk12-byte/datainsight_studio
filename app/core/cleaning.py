"""
One-click data cleaning with before/after metrics.

Strategy:
  * trim whitespace on text columns
  * convert empty strings to NaN
  * coerce numeric-looking object columns
  * normalise inconsistent categories (case/whitespace)
  * fill missing numerics with median, text with mode
  * drop exact duplicate rows
  * cap outliers to IQR bounds (winsorise)
  * strip unwanted special characters from cell values
  * fix likely spelling mistakes via fuzzy matching within categories
  * resolve abbreviated column names (from legend sheet, AI, or built-in)
  * decode numeric-coded categories (1=Male, 2=Female, etc.)
  * preserve integer dtypes after cleaning
"""
from __future__ import annotations

import re
import numpy as np
import pandas as pd

from . import quality


# Default cleaning recipe (used by the one-click button and the gate).
DEFAULT_OPTS = {
    "trim_text": True,
    "coerce_numeric": True,
    "normalize_categories": True,
    "drop_duplicates": True,
    "missing_numeric": "median",   # median | mean | zero | drop | none
    "missing_text": "mode",        # mode | constant | drop | none
    "text_constant": "Unknown",
    "cap_outliers": True,
}


def clean_custom(df: pd.DataFrame, opts: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """Configurable cleaning. `opts` overrides DEFAULT_OPTS keys."""
    o = {**DEFAULT_OPTS, **(opts or {})}
    before = quality.health_score(df)["score"]
    rows_before = len(df)
    miss_before = int(df.isna().sum().sum())

    out = df.copy()

    # Trim text, blank -> NaN
    if o["trim_text"]:
        for c in out.select_dtypes(include=["object", "string"]).columns:
            out[c] = out[c].astype("string").str.strip().replace("", pd.NA)

    # Coerce numeric-like object columns
    if o["coerce_numeric"]:
        ti = quality.type_issues(df)
        if not ti.empty:
            for c in ti["column"]:
                if c in out.columns:
                    out[c] = pd.to_numeric(out[c], errors="coerce")

    # Normalise inconsistent categories
    if o["normalize_categories"]:
        inc = quality.inconsistent_categories(df)
        if not inc.empty:
            for c in inc["column"]:
                if c in out.columns:
                    out[c] = out[c].astype("string").str.strip().str.title()

    # Fill / drop missing -- numeric
    mn = o["missing_numeric"]
    for c in out.select_dtypes(include=[np.number]).columns:
        if out[c].isna().any():
            if mn == "median":
                out[c] = out[c].fillna(out[c].median())
            elif mn == "mean":
                out[c] = out[c].fillna(out[c].mean())
            elif mn == "zero":
                out[c] = out[c].fillna(0)
            elif mn == "drop":
                out = out[out[c].notna()]
            # "none" -> leave as-is

    # Fill / drop missing -- text
    mt = o["missing_text"]
    for c in out.select_dtypes(exclude=[np.number]).columns:
        if out[c].isna().any():
            if mt == "mode":
                m = out[c].mode(dropna=True)
                if not m.empty:
                    out[c] = out[c].fillna(m.iloc[0])
            elif mt == "constant":
                out[c] = out[c].fillna(o["text_constant"])
            elif mt == "drop":
                out = out[out[c].notna()]

    # Drop duplicates
    if o["drop_duplicates"]:
        out = out.drop_duplicates()
    out = out.reset_index(drop=True)

    # Cap outliers
    capped = 0
    if o["cap_outliers"]:
        for c in out.select_dtypes(include=[np.number]).columns:
            s = out[c]
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            iqr = q3 - q1
            if iqr == 0:
                continue
            lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            capped += int(((s < lo) | (s > hi)).sum())
            out[c] = s.clip(lo, hi)

    # Restore integer dtype: fillna and clip silently promote int -> float.
    # Also cast float columns whose values are ALL whole numbers (e.g. a CSV
    # loaded an int column with NaN as float64, now NaN is filled).
    for c in out.select_dtypes(include=[np.number]).columns:
        s = out[c]
        if s.isna().any():
            continue  # still has NaN — can't be int
        try:
            if (s == np.floor(s)).all():
                out[c] = s.astype(np.int64)
        except (ValueError, OverflowError, TypeError):
            pass

    after = quality.health_score(out)["score"]
    summary = {
        "score_before": before,
        "score_after": after,
        "score_delta": round(after - before, 1),
        "rows_before": rows_before,
        "rows_after": len(out),
        "rows_removed": rows_before - len(out),
        "missing_before": miss_before,
        "missing_after": int(out.isna().sum().sum()),
        "outliers_capped": capped,
    }
    return out, summary


def clean(df: pd.DataFrame, cap_outliers: bool = True) -> tuple[pd.DataFrame, dict]:
    """One-click cleaning with the default recipe (kept for back-compat)."""
    return clean_custom(df, {"cap_outliers": cap_outliers})


# =====================================================================
# Smart data sanitisation -- special chars, spelling, and abbreviations
# =====================================================================

# Characters that are almost never meaningful inside data cells.
_JUNK_CHARS = re.compile(r"[^\w\s.,;:'\"\-/()%@&#+$]", re.UNICODE)


def strip_special_chars(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Remove stray special characters from text columns.

    Keeps letters, digits, whitespace, and common punctuation that is normally
    meaningful in data (., ; : ' " - / ( ) % @ & # + $).
    Returns (cleaned_df, count_of_cells_changed).
    """
    out = df.copy()
    changed = 0
    for c in out.select_dtypes(include=["object", "string"]).columns:
        before = out[c].astype("string")
        after = before.str.replace(_JUNK_CHARS, "", regex=True).str.strip()
        mask = (before != after) & before.notna()
        changed += int(mask.sum())
        out[c] = after.where(after != "", pd.NA)
    return out, changed


def fix_spelling_in_categories(df: pd.DataFrame,
                                similarity_threshold: float = 0.80
                                ) -> tuple[pd.DataFrame, dict]:
    """Fix likely spelling mistakes inside categorical (text) columns.

    For each low-cardinality text column (<=200 unique values), groups together
    values that look very similar (using SequenceMatcher) and replaces rare
    variants with the most frequent one.  Only merges when one value is clearly
    rarer than the other (frequency ratio >= 2:1) to avoid false positives like
    "Male" / "Female".

    Returns (cleaned_df, {column: [(typo, corrected_to), ...]}).
    """
    from difflib import SequenceMatcher

    out = df.copy()
    corrections: dict[str, list[tuple[str, str]]] = {}

    for c in out.select_dtypes(include=["object", "string"]).columns:
        uniq = out[c].dropna().astype(str).str.strip()
        vals = uniq.value_counts()
        if len(vals) < 2 or len(vals) > 200:
            continue

        labels = list(vals.index)
        merged: dict[str, str] = {}  # typo -> canonical
        used = set()

        for i, canonical in enumerate(labels):
            if canonical in used:
                continue
            for j in range(i + 1, len(labels)):
                variant = labels[j]
                if variant in used:
                    continue
                ratio = SequenceMatcher(None,
                                        canonical.lower(),
                                        variant.lower()).ratio()
                if ratio >= similarity_threshold:
                    freq_canon = vals[canonical]
                    freq_variant = vals[variant]
                    # Only merge when one is clearly rarer (avoids Male/Female)
                    hi, lo = max(freq_canon, freq_variant), min(freq_canon, freq_variant)
                    if hi < 2 * lo:
                        continue
                    # keep the more frequent one as canonical
                    if freq_canon >= freq_variant:
                        merged[variant] = canonical
                    else:
                        merged[canonical] = variant
                        canonical = variant
                    used.add(variant)

        if merged:
            corrections[c] = [(k, v) for k, v in merged.items()]
            out[c] = out[c].astype("string").replace(merged)

    return out, corrections


# ---- Column-name abbreviation resolution ----

# Built-in common abbreviations (fallback when no AI and no legend sheet).
_COMMON_ABBREVS: dict[str, str] = {
    "alco": "alcohol", "gluc": "glucose", "chol": "cholesterol",
    "bp": "blood_pressure", "hr": "heart_rate", "temp": "temperature",
    "ht": "height", "wt": "weight", "bmi": "body_mass_index",
    "hb": "hemoglobin", "rbc": "red_blood_cells", "wbc": "white_blood_cells",
    "plt": "platelet_count", "hba1c": "glycated_hemoglobin",
    "tg": "triglycerides", "hdl": "hdl_cholesterol", "ldl": "ldl_cholesterol",
    "sbp": "systolic_bp", "dbp": "diastolic_bp",
    "amt": "amount", "qty": "quantity", "prc": "price", "desc": "description",
    "cat": "category", "dt": "date", "ts": "timestamp", "yr": "year",
    "mo": "month", "dept": "department", "emp": "employee", "mgr": "manager",
    "loc": "location", "addr": "address", "tel": "telephone",
    "txn": "transaction", "acct": "account",
    "bal": "balance", "rev": "revenue", "exp": "expenses",
    "avg": "average", "cnt": "count", "pct": "percentage",
    "num": "number", "id": "identifier", "org": "organization",
    "prod": "product", "cust": "customer", "inv": "inventory",
    "vol": "volume", "freq": "frequency", "dur": "duration",
    "stat": "status", "lvl": "level", "src": "source", "dest": "destination",
    "ref": "reference", "gen": "gender", "dob": "date_of_birth",
    "edu": "education", "occ": "occupation", "sal": "salary",
    "pos": "position", "eval": "evaluation", "perf": "performance",
}


def suggest_column_renames(df: pd.DataFrame,
                           legend: dict[str, str] | None = None,
                           ai_suggestions: dict[str, str] | None = None,
                           ) -> dict[str, str]:
    """Suggest full names for abbreviated column names.

    Priority order:
      1. Legend sheet mapping (exact match on column name)
      2. AI suggestions (if Ollama returned any)
      3. Built-in common-abbreviation dictionary

    Only suggests a rename when the current column name looks short/abbreviated
    (<= 6 chars, or matches a known abbreviation). Returns {old_name: suggested_name}.
    """
    suggestions: dict[str, str] = {}
    legend = legend or {}
    ai_suggestions = ai_suggestions or {}

    for col in df.columns:
        col_clean = str(col).strip()
        col_lower = col_clean.lower().replace(" ", "_")

        # 1) Legend sheet (exact match, case-insensitive)
        for k, v in legend.items():
            if (k.strip().lower() == col_lower
                    or k.strip().lower() == col_clean.lower()):
                suggestions[col_clean] = v.strip()
                break
        if col_clean in suggestions:
            continue

        # 2) AI suggestion
        if col_clean in ai_suggestions:
            suggestions[col_clean] = ai_suggestions[col_clean]
            continue

        # 3) Built-in abbreviation dictionary (only for short names)
        if len(col_clean) <= 6 or col_lower in _COMMON_ABBREVS:
            match = _COMMON_ABBREVS.get(col_lower)
            if match:
                suggestions[col_clean] = match.replace("_", " ").title()

    return suggestions


def apply_column_renames(df: pd.DataFrame,
                         renames: dict[str, str]) -> pd.DataFrame:
    """Apply confirmed column renames to the dataframe."""
    mapping = {k: v for k, v in renames.items() if k != v and v.strip()}
    if not mapping:
        return df
    return df.rename(columns=mapping)


# ---- Encoded-value decoding (1=Male, 2=Female, etc.) ----

def detect_encoded_columns(df: pd.DataFrame) -> list[str]:
    """Find columns that look like they use numeric codes for categories.

    Heuristic: integer-like column with a small number of unique values
    (2-15) and the column name suggests a categorical meaning.
    """
    candidates = []
    for c in df.columns:
        s = df[c].dropna()
        if s.empty:
            continue
        # Must be numeric
        if not pd.api.types.is_numeric_dtype(s):
            continue
        nuniq = int(s.nunique())
        # Too many or too few unique values -> not an encoded column
        if nuniq < 2 or nuniq > 15:
            continue
        # All values should be whole numbers (0, 1, 2, 3, ...)
        try:
            if not (s == s.astype(int)).all():
                continue
        except (ValueError, TypeError):
            continue
        # Skip columns whose values span a wide range (likely actual numbers)
        val_range = int(s.max() - s.min())
        if val_range > 15:
            continue
        candidates.append(c)
    return candidates


def apply_value_decoding(df: pd.DataFrame,
                         decode_map: dict[str, dict]
                         ) -> pd.DataFrame:
    """Replace encoded numeric values with their labels.

    decode_map: {column_name: {str(code): label, ...}}
    Example: {"gender": {"1": "Male", "2": "Female"}}
    """
    out = df.copy()
    for col, mapping in decode_map.items():
        if col not in out.columns or not mapping:
            continue
        # Build a mapping with both int and string keys for robust matching
        full_map = {}
        for k, v in mapping.items():
            full_map[k] = v
            try:
                full_map[int(k)] = v
                full_map[float(k)] = v
            except (ValueError, TypeError):
                pass
        out[col] = out[col].map(lambda x, fm=full_map: fm.get(x, x))
    return out
