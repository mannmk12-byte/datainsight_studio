"""Reusable HTML/Streamlit UI components (glass cards, KPIs, gauges)."""
from __future__ import annotations

import streamlit as st


def kpi_card(label: str, value: str, trend: str = "", delay: int = 1) -> str:
    return f"""
    <div class="glass kpi fade-up d{delay}">
      <div class="label">{label}</div>
      <div class="value">{value}</div>
      <div class="trend">{trend}</div>
    </div>"""


def kpi_row(items: list[tuple[str, str, str]]):
    cols = st.columns(len(items))
    for i, (col, (label, value, trend)) in enumerate(zip(cols, items), 1):
        col.markdown(kpi_card(label, value, trend, (i % 6) + 1), unsafe_allow_html=True)


def severity_pill(sev: str) -> str:
    cls = {"Good": "good", "Warning": "warn", "Critical": "crit"}.get(sev, "good")
    return f'<span class="pill {cls}">{sev}</span>'


def progress_bar(pct: float) -> str:
    pct = max(0, min(100, pct))
    return f'<div class="bar"><span style="width:{pct}%"></span></div>'


def glass(content_html: str, delay: int = 1) -> str:
    return f'<div class="glass fade-up d{delay}">{content_html}</div>'


def data_table(df, max_rows: int = 200) -> str:
    """Render a DataFrame as a themed, scrollable HTML table.

    Streamlit's native st.dataframe paints its grid from a JS theme tied to the
    browser color-scheme, so it ignores the app's light/dark toggle. This HTML
    table styles via CSS variables and therefore always follows the app theme.
    """
    shown = df.head(max_rows).copy()
    table_html = shown.to_html(index=False, border=0, classes="dz-table",
                               escape=True, na_rep="—")
    return f'<div class="dz-table-wrap">{table_html}</div>'


def stage_tracker(stages: list[str]):
    """Animated processing stage list."""
    html = ""
    for s in stages:
        html += f'<div class="stage"><span class="dot">✓</span><span>{s}</span></div>'
    st.markdown(f'<div class="glass">{html}</div>', unsafe_allow_html=True)
