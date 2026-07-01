"""
PII (personally identifiable information) detection and masking — offline,
regex + column-name heuristics. Helps users anonymise sensitive fields before
sharing a dataset or report.
"""
from __future__ import annotations

import re

import pandas as pd

_PATTERNS = {
    "Email": re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$"),
    "Phone": re.compile(r"^\+?\d[\d\s().-]{7,}\d$"),
    "SSN": re.compile(r"^\d{3}-\d{2}-\d{4}$"),
    "Credit card": re.compile(r"^(?:\d[ -]?){13,16}$"),
    "IP address": re.compile(r"^\d{1,3}(\.\d{1,3}){3}$"),
}

_NAME_HINTS = ("name", "first_name", "last_name", "surname", "fullname", "full name")
_ADDR_HINTS = ("address", "street", "city", "zip", "postal", "postcode")
_OTHER_HINTS = {
    "Date of birth": ("dob", "birth", "date of birth"),
    "ID": ("ssn", "passport", "national id", "aadhaar", "customer id", "user id"),
}


def detect_pii(df: pd.DataFrame, sample: int = 300) -> dict[str, str]:
    """Return {column: pii_type} for columns that look like PII."""
    found: dict[str, str] = {}
    for c in df.columns:
        # dates are never PII here; skip them so timestamps aren't misread.
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            continue
        col_l = str(c).lower()
        s = df[c].dropna().astype(str).head(sample)
        if s.empty:
            continue

        # 1) value-pattern match (only on text columns, to avoid numeric IDs
        #    being misread as phone/card numbers)
        kind = None
        if not pd.api.types.is_numeric_dtype(df[c]):
            for label, pat in _PATTERNS.items():
                if s.str.match(pat).mean() >= 0.6:
                    kind = label
                    break

        # 2) column-name heuristics
        if kind is None:
            if any(h in col_l for h in _NAME_HINTS):
                kind = "Name"
            elif any(h in col_l for h in _ADDR_HINTS):
                kind = "Address"
            else:
                for label, hints in _OTHER_HINTS.items():
                    if any(h in col_l for h in hints):
                        kind = label
                        break

        if kind:
            found[c] = kind
    return found


def mask_value(v, kind: str = "") -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return v
    s = str(v)
    if kind == "Email" and "@" in s:
        user, _, domain = s.partition("@")
        head = user[0] if user else ""
        return f"{head}***@{domain}"
    if len(s) <= 2:
        return "•" * len(s)
    return s[0] + "•" * (len(s) - 2) + s[-1]


def mask_columns(df: pd.DataFrame, cols: list[str], kinds: dict[str, str] | None = None) -> pd.DataFrame:
    kinds = kinds or {}
    out = df.copy()
    for c in cols:
        if c in out.columns:
            out[c] = out[c].map(lambda v: mask_value(v, kinds.get(c, "")))
    return out
