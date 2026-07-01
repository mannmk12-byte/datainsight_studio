"""
Intelligent insight engine — generates business-style insights purely from
statistical rules. No external APIs, fully offline.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import eda, quality


def _fmt_pct(x: float) -> str:
    return f"{x:.1f}%"


def generate(df: pd.DataFrame) -> dict:
    findings: list[str] = []
    opportunities: list[str] = []
    risks: list[str] = []
    recommendations: list[str] = []

    rows, cols = df.shape

    # --- Quality-driven findings ---
    total_cells = df.size or 1
    miss = int(df.isna().sum().sum())
    miss_pct = miss / total_cells * 100
    if miss:
        findings.append(f"{_fmt_pct(miss_pct)} of all data cells contain missing values.")
        if miss_pct > 5:
            risks.append(
                f"Missing data ({_fmt_pct(miss_pct)}) may bias analysis; "
                "consider imputation or source review."
            )
            recommendations.append("Run the Data Cleaning Center to impute or remove missing values.")

    dups = quality.duplicate_rows(df)
    if dups:
        findings.append(f"{dups:,} duplicate records detected ({_fmt_pct(dups / max(rows,1) * 100)}).")
        risks.append("Duplicate records can inflate counts and distort aggregates.")
        recommendations.append("De-duplicate the dataset before reporting metrics.")

    # --- Correlation insights ---
    for a, b, v in eda.top_correlations(df, k=3):
        strength = "strong" if abs(v) >= 0.7 else "moderate" if abs(v) >= 0.4 else "weak"
        direction = "positive" if v > 0 else "negative"
        if abs(v) >= 0.4:
            findings.append(
                f"{a} shows a {strength} {direction} correlation with {b} (r = {v:.2f})."
            )
            if abs(v) >= 0.7:
                opportunities.append(
                    f"The relationship between {a} and {b} could drive predictive modelling."
                )

    # --- Distribution / skew insights ---
    desc = eda.describe(df)
    if not desc.empty:
        for _, r in desc.iterrows():
            if pd.notna(r["skewness"]) and abs(r["skewness"]) > 1:
                side = "right" if r["skewness"] > 0 else "left"
                findings.append(f"{r['column']} is heavily {side}-skewed (skew = {r['skewness']:.2f}).")

    # --- Category insights ---
    cats = eda.category_summary(df)
    for c, vc in cats.items():
        if len(vc):
            top = vc.index[0]
            share = vc.iloc[0] / vc.sum() * 100
            findings.append(f"In {c}, '{top}' is the leading category at {_fmt_pct(share)} of records.")
            if share > 50:
                opportunities.append(f"'{top}' dominates {c} — a focused segment worth deeper analysis.")

    # --- Time-series insights ---
    date_cols = eda.detect_datetime_cols(df)
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if date_cols and num_cols:
        ts = eda.timeseries(df, date_cols[0], num_cols[0])
        if not ts.empty and len(ts) > 1:
            last = ts["growth_pct"].dropna()
            if not last.empty:
                recent = last.iloc[-1]
                trend = "upward" if recent > 0 else "downward"
                findings.append(
                    f"{num_cols[0]} shows a {trend} trend over time "
                    f"(latest period {recent:+.1f}%)."
                )

    health = quality.health_score(df)
    summary = (
        f"This dataset contains {rows:,} records across {cols} columns with an overall "
        f"data-health score of {health['score']}/100. "
    )
    if miss_pct < 1 and dups == 0:
        summary += "Data quality is excellent and ready for analysis."
    elif health["score"] >= 75:
        summary += "Data quality is good with minor issues to address."
    else:
        summary += "Data quality requires cleaning before reliable conclusions can be drawn."

    if not recommendations:
        recommendations.append("Dataset is clean — proceed to dashboard and reporting.")
    if not opportunities:
        opportunities.append("Explore correlations and category breakdowns in the dashboard.")

    return {
        "executive_summary": summary,
        "key_findings": findings or ["No notable statistical patterns detected."],
        "opportunities": opportunities,
        "risks": risks or ["No major data risks detected."],
        "recommendations": recommendations,
    }
