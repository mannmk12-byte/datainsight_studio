"""
DataInsight Studio — premium offline data analytics platform.
Entry point. Run with:  streamlit run app/main.py
"""
from __future__ import annotations

import logging
import os
import tempfile
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from core import (quality, cleaning, eda, insights, loader, summary,
                  chart_image, transform, forecast, ai_assist, ml, automl,
                  copilot)
from reports import pdf_report, excel_report
import streamlit.components.v1 as components
from ui import theme, components as C, charts, effects


# ----------------------------------------------------------------------
def _log_file():
    """A user-writable log path (the install dir under Program Files is read-only)."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~") or tempfile.gettempdir()
    folder = os.path.join(base, "DataInsight Studio")
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "datainsight.log")
        open(path, "a").close()          # confirm it's writable
        return path
    except Exception:
        try:
            return os.path.join(tempfile.gettempdir(), "datainsight.log")
        except Exception:
            return None


_handlers = [logging.StreamHandler()]
_lf = _log_file()
if _lf:
    try:
        _handlers.insert(0, logging.FileHandler(_lf, encoding="utf-8"))
    except Exception:
        pass

# Point matplotlib's cache at a writable folder too (its default can land in the
# read-only install dir inside a packaged build).
try:
    _mpl = os.path.join(os.path.dirname(_lf) if _lf else tempfile.gettempdir(),
                        "mpl-cache")
    os.makedirs(_mpl, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", _mpl)
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=_handlers,
)
log = logging.getLogger("datainsight")

st.set_page_config(page_title="DataInsight Studio", page_icon="📊",
                   layout="wide", initial_sidebar_state="expanded")


# ----------------------------- caching --------------------------------
@st.cache_data(ttl=120, show_spinner=False)
def _ai_ready() -> bool:
    """Cached AI-availability check (avoids pinging the local AI every rerun)."""
    return ai_assist.available()


@st.cache_data(show_spinner=False)
def _load(name: str, data: bytes) -> pd.DataFrame:
    df = loader.load_dataframe(name, data)
    if len(df) > 50_000:
        df = loader.downcast(df)
    return df


@st.cache_data(show_spinner=False)
def _report(_df: pd.DataFrame, key: str) -> dict:
    return quality.full_report(_df)


@st.cache_data(show_spinner=False)
def _stats(_df: pd.DataFrame, key: str):
    return eda.describe(_df)


@st.cache_data(show_spinner=False)
def _insights(_df: pd.DataFrame, key: str):
    return insights.generate(_df)


# ----------------------------- session --------------------------------
def init_state():
    # App is light-mode only.
    st.session_state["theme"] = "light"
    st.session_state.setdefault("df", None)
    st.session_state.setdefault("clean_df", None)
    st.session_state.setdefault("fname", None)
    st.session_state.setdefault("studio", False)
    st.session_state.setdefault("report_charts", [])


def dark() -> bool:
    # Dark mode removed — charts always render in the light palette.
    return False


# ----------------------------- views ----------------------------------
def landing():
    st.markdown("""
    <div class="hero fade-up">
      <div class="logo">📊</div>
      <div class="badge">Offline Analytics Platform</div>
      <h1>DataInsight Studio</h1>
      <div class="author">By Mxnnzhere</div>
      <p>Transform Raw Data Into Actionable Intelligence</p>
    </div>""", unsafe_allow_html=True)

    # ---- Upload section sits right below the hero/logo ----
    st.write("")
    st.markdown("### Upload your dataset")
    up = st.file_uploader("Drag & drop a CSV or XLSX file",
                          type=["csv", "xlsx", "xls"], label_visibility="collapsed")
    if up is not None:
        process_upload(up)

    # ---- Feature highlights below the upload box ----
    st.write("")
    st.markdown("#### Why DataInsight Studio")
    c1, c2, c3 = st.columns(3)
    feats = [
        ("🔍", "Automated Quality Analysis", "Detect missing values, duplicates, outliers, type issues and more — instantly."),
        ("✨", "One-Click Cleaning", "Fix problems automatically and watch your health score improve in real time."),
        ("📈", "Insights & Reports", "Generate professional PDF and Excel reports — no internet required."),
    ]
    for col, (ic, t, d), i in zip([c1, c2, c3], feats, range(1, 4)):
        col.markdown(
            f"<div class='glass feature-card fade-up d{i}'>"
            f"<div class='fc-icon'>{ic}</div>"
            f"<h3>{t}</h3><p>{d}</p></div>",
            unsafe_allow_html=True)


def process_upload(up):
    stages = ["Reading Dataset", "Detecting Missing Values", "Detecting Duplicates",
              "Detecting Outliers", "Building Dashboard", "Generating Reports"]
    box = st.empty()
    raw_bytes = up.getvalue()
    df = _load(up.name, raw_bytes)
    # Show all stages at once — no artificial per-stage sleep that froze the page.
    html = "".join(
        f'<div class="stage"><span class="dot">✓</span><span>{x}</span></div>'
        for x in stages)
    box.markdown(f'<div class="glass">{html}</div>', unsafe_allow_html=True)
    st.session_state.df = df
    st.session_state.fname = up.name
    st.session_state.clean_df = None
    # Store raw bytes so the legend-sheet scanner can access them later
    st.session_state["_raw_bytes"] = raw_bytes
    log.info("Loaded %s rows=%d cols=%d", up.name, len(df), df.shape[1])
    st.success(f"✓ Loaded {len(df):,} rows × {df.shape[1]} columns")
    st.rerun()


def dashboard(df, rep):
    st.markdown("## Dashboard")
    if st.session_state.clean_df is None:
        st.warning("📋 This is your **original, uncleaned** data — review the issues "
                   "below, then go to **Cleaning** (next step) to fix them. The rest of "
                   "the app unlocks after cleaning, and you'll be able to compare the "
                   "before vs. after.")
    else:
        st.success("✨ Showing your **cleaned** data. Compare it with the original on "
                   "the **Cleaning** page (before → after).")
    C.kpi_row([
        ("Total Records", f"{rep['rows']:,}", "rows in dataset"),
        ("Total Columns", f"{rep['cols']}", "features"),
        ("Missing Values", f"{rep['missing_total']:,}", "cells"),
    ])
    st.write("")
    C.kpi_row([
        ("Duplicates", f"{rep['duplicates']:,}", "repeated rows"),
        ("Outliers", f"{rep['outliers_total']:,}", "extreme values"),
        ("Health Score", f"{rep['health']['score']}", "out of 100"),
    ])

    st.write("")
    left, right = st.columns([1, 1.4])
    with left:
        st.markdown("#### Dataset Health Center")
        st.plotly_chart(charts.gauge(rep["health"]["score"], dark()),
                        use_container_width=True)
    with right:
        st.markdown("#### Issue Breakdown")
        for it in rep["health"]["issues"]:
            st.markdown(
                f"<div class='glass' style='margin-bottom:10px'>"
                f"<div style='display:flex;justify-content:space-between'>"
                f"<b>{it['issue']}</b>{C.severity_pill(it['severity'])}</div>"
                f"<div style='color:var(--muted);font-size:.85rem;margin:6px 0'>"
                f"{it['count']:,} ({it['pct']}%)</div>"
                f"{C.progress_bar(min(it['pct']*4,100))}</div>",
                unsafe_allow_html=True)

    st.markdown("#### Data Preview")
    st.dataframe(df.head(100), use_container_width=True, height=320)


def cleaning_view(df):
    st.markdown("## 🧹 Clean & Prepare Data")
    st.caption("Choose exactly what to keep, filter and clean — then apply "
               "to unlock the rest of the app on your prepared data.")

    all_cols = list(df.columns)

    with st.expander("① Columns — keep only what you need", expanded=True):
        keep = st.multiselect("Columns to keep", all_cols, default=all_cols)
    work_cols = keep or all_cols

    with st.expander("② Filter rows (optional)"):
        n = int(st.number_input("How many row filters?", 0, 5, 0, 1))
        filters = []
        for i in range(n):
            fc1, fc2, fc3 = st.columns([2, 1.6, 2])
            col = fc1.selectbox(f"Column #{i + 1}", work_cols, key=f"flt_col_{i}")
            op = fc2.selectbox("Condition", transform.FILTER_OPS, key=f"flt_op_{i}")
            val = fc3.text_input("Value", key=f"flt_val_{i}",
                                 placeholder="e.g. 100  or  West,East")
            filters.append({"col": col, "op": op, "value": val})

    num_opts = [c for c in work_cols if pd.api.types.is_numeric_dtype(df[c])] or work_cols
    with st.expander("③ Convert units / rescale a column (optional)"):
        st.caption("Turn e.g. age in **days → years**, or **seconds → minutes**. "
                   "The converted values flow into every chart, statistic and report.")
        ncv = int(st.number_input("How many conversions?", 0, 5, 0, 1, key="cv_n"))
        conversions = []
        for i in range(ncv):
            col = st.selectbox(f"Column #{i + 1}", num_opts, key=f"cv_col_{i}")
            method = st.radio("Convert by", ["Time units", "Custom factor"],
                              key=f"cv_m_{i}", horizontal=True)
            if method == "Time units":
                u = st.columns(2)
                fu = u[0].selectbox("From", transform.TIME_LIST, index=3, key=f"cv_f_{i}")
                tu = u[1].selectbox("To", transform.TIME_LIST, index=6, key=f"cv_t_{i}")
                conv = {"col": col, "kind": "time", "fu": fu, "tu": tu}
            else:
                fac = st.number_input("Multiply each value by", value=1.0,
                                      format="%.6f", key=f"cv_fac_{i}")
                conv = {"col": col, "kind": "factor", "factor": fac}
            conv["new"] = st.text_input("Rename column to (optional)",
                                        key=f"cv_nm_{i}",
                                        placeholder=f"e.g. {col} (years)")
            conversions.append(conv)
            if i < ncv - 1:
                st.divider()

    # ---- ④ Smart Data Sanitisation (special chars, spelling, abbreviations) ----
    with st.expander("④ Smart data sanitisation", expanded=False):
        st.caption("Clean special characters, fix spelling mistakes in categories, "
                   "and expand abbreviated column names — all before the main clean.")

        sc1, sc2 = st.columns(2)
        do_special = sc1.checkbox("Strip stray special characters", value=True,
                                  help="Removes weird symbols (e.g. §©®™•…) from text "
                                       "cells while keeping normal punctuation.")
        do_spelling = sc2.checkbox("Fix likely spelling mistakes", value=True,
                                   help="Groups very similar category values (e.g. "
                                        "'Femail' → 'Female') and unifies them.")
        do_abbreviations = st.checkbox(
            "Detect & expand abbreviated column names", value=True,
            help="Suggests full names for short column names like 'alco' → 'Alcohol'. "
                 "Uses the legend sheet in your Excel file (if any), AI (if connected), "
                 "or a built-in dictionary.")

        if do_abbreviations:
            # Detect abbreviation suggestions
            if st.button("🔍 Scan for abbreviations", use_container_width=True):
                legend = None
                ai_sugg = None
                fname = st.session_state.get("fname", "")

                # 1) Try to read a legend sheet from the uploaded Excel file
                if fname.lower().endswith((".xlsx", ".xls")):
                    # Re-read the raw bytes from the uploader's cache
                    try:
                        from core import loader
                        raw_bytes = st.session_state.get("_raw_bytes")
                        if raw_bytes:
                            legend = loader.find_legend_sheet(raw_bytes)
                            if legend:
                                st.info(f"📖 Found a legend/abbreviation sheet with "
                                        f"{len(legend)} entries — using it as primary source.")
                    except Exception:
                        pass

                # 2) Try AI suggestions
                if _ai_ready():
                    with st.spinner("Asking AI to resolve abbreviations…"):
                        ai_sugg = ai_assist.resolve_abbreviations(work_cols)
                    if ai_sugg:
                        st.info(f"🤖 AI suggested {len(ai_sugg)} rename(s).")

                # 3) Build combined suggestions
                suggestions = cleaning.suggest_column_renames(
                    df[work_cols], legend=legend, ai_suggestions=ai_sugg)

                if suggestions:
                    st.session_state["_abbrev_suggestions"] = suggestions
                else:
                    st.session_state["_abbrev_suggestions"] = {}
                    st.success("All column names look fine — no abbreviations detected.")

        # Show editable rename dialog if suggestions exist
        abbrev = st.session_state.get("_abbrev_suggestions", {})
        if abbrev:
            st.markdown("##### ✏️ Confirm column renames")
            st.caption("Edit any suggestion below, or clear a field to skip that rename.")
            confirmed = {}
            for old_name, suggested in abbrev.items():
                new_name = st.text_input(
                    f"`{old_name}` →",
                    value=suggested,
                    key=f"rename_{old_name}",
                    placeholder="Leave empty to skip")
                if new_name and new_name.strip():
                    confirmed[old_name] = new_name.strip()

            rc1, rc2 = st.columns(2)
            if rc1.button("✅ Save renames", type="primary", use_container_width=True):
                st.session_state["_confirmed_renames"] = confirmed
                st.toast(f"✓ {len(confirmed)} rename(s) saved — they'll apply when "
                         "you click 'Apply & prepare data'.", icon="✅")
            if rc2.button("🗑️ Clear all", use_container_width=True):
                st.session_state.pop("_abbrev_suggestions", None)
                st.session_state.pop("_confirmed_renames", None)
                st.rerun()

        # Show saved renames summary
        saved_renames = st.session_state.get("_confirmed_renames", {})
        if saved_renames:
            st.markdown(
                "<div class='glass' style='padding:12px 16px; margin-top:8px'>"
                "<b>Renames queued:</b> " +
                " · ".join(f"<code>{k}</code> → <b>{v}</b>"
                           for k, v in saved_renames.items()) +
                "</div>", unsafe_allow_html=True)

    # ---- ⑤ Decode encoded values (1=Male, 2=Female, etc.) ----
    with st.expander("⑤ Decode numeric codes (e.g. 1=Male, 2=Female)", expanded=False):
        st.caption("Some datasets use numbers to represent categories "
                   "(e.g. gender: 1=Male, 2=Female). Scan your data to detect "
                   "these, then review and customise the mappings before applying.")

        if st.button("🔍 Scan for encoded columns", use_container_width=True):
            encoded_cols = cleaning.detect_encoded_columns(df[work_cols])
            if not encoded_cols:
                st.success("No encoded columns detected — all numeric columns look "
                           "like real numbers.")
                st.session_state["_encoded_suggestions"] = {}
            else:
                suggestions: dict[str, dict] = {}
                # Try AI for each encoded column
                for ec in encoded_cols:
                    uniq = sorted(df[ec].dropna().unique().tolist())
                    ai_map = None
                    if _ai_ready():
                        sample = df[work_cols].head(5).to_csv(index=False)
                        with st.spinner(f"Asking AI about `{ec}` ({uniq})…"):
                            ai_map = ai_assist.decode_encoded_values(
                                ec, uniq, sample_rows=sample)
                    if ai_map:
                        suggestions[ec] = ai_map
                    else:
                        # No AI — create empty mapping for user to fill in
                        suggestions[ec] = {str(int(v)): "" for v in uniq}
                st.session_state["_encoded_suggestions"] = suggestions
                st.info(f"Found {len(encoded_cols)} column(s) that may use numeric "
                        f"codes: {', '.join(encoded_cols)}")

        # Show editable decode dialog
        enc_sugg = st.session_state.get("_encoded_suggestions", {})
        if enc_sugg:
            st.markdown("##### ✏️ Confirm value mappings")
            st.caption("Edit the labels for each code. Leave a label empty to keep "
                       "the original number. Clear all labels in a column to skip it.")
            confirmed_decode: dict[str, dict] = {}
            for col_name, mapping in enc_sugg.items():
                st.markdown(f"**`{col_name}`** — {len(mapping)} unique values")
                col_map = {}
                dc1, dc2 = st.columns(2)
                for i, (code, label) in enumerate(mapping.items()):
                    target_col = dc1 if i % 2 == 0 else dc2
                    new_label = target_col.text_input(
                        f"{code} =",
                        value=label,
                        key=f"decode_{col_name}_{code}",
                        placeholder=f"Label for {code}")
                    if new_label and new_label.strip():
                        col_map[code] = new_label.strip()
                if col_map:
                    confirmed_decode[col_name] = col_map
                st.divider()

            dc_c1, dc_c2 = st.columns(2)
            if dc_c1.button("✅ Save decode mappings", type="primary",
                            use_container_width=True):
                st.session_state["_confirmed_decode"] = confirmed_decode
                total = sum(len(v) for v in confirmed_decode.values())
                st.toast(f"✓ {total} mapping(s) saved — they'll apply when "
                         "you click 'Apply & prepare data'.", icon="✅")
            if dc_c2.button("🗑️ Clear decode", use_container_width=True):
                st.session_state.pop("_encoded_suggestions", None)
                st.session_state.pop("_confirmed_decode", None)
                st.rerun()

        # Show saved decode summary
        saved_decode = st.session_state.get("_confirmed_decode", {})
        if saved_decode:
            parts = []
            for col_name, mapping in saved_decode.items():
                vals = ", ".join(f"{k}={v}" for k, v in mapping.items())
                parts.append(f"<code>{col_name}</code>: {vals}")
            st.markdown(
                "<div class='glass' style='padding:12px 16px; margin-top:8px'>"
                "<b>Decode mappings queued:</b><br>" +
                "<br>".join(parts) +
                "</div>", unsafe_allow_html=True)

    with st.expander("⑥ Cleaning options", expanded=True):
        oc1, oc2 = st.columns(2)
        trim = oc1.checkbox("Trim spaces & blanks", value=True)
        coerce = oc1.checkbox("Fix numbers stored as text", value=True)
        norm = oc1.checkbox("Standardise category text", value=True)
        dedupe = oc1.checkbox("Drop duplicate rows", value=True)
        cap = oc1.checkbox("Cap extreme outliers (IQR)", value=True)
        miss_num = oc2.selectbox("Missing numbers →",
                                 ["median", "mean", "zero", "drop rows", "leave"])
        miss_txt = oc2.selectbox("Missing text →",
                                 ["most common", "constant 'Unknown'", "drop rows", "leave"])

    if st.button("✅ Apply & prepare data", type="primary", use_container_width=True):
        opts = {
            "trim_text": trim, "coerce_numeric": coerce,
            "normalize_categories": norm, "drop_duplicates": dedupe,
            "cap_outliers": cap,
            "missing_numeric": {"median": "median", "mean": "mean", "zero": "zero",
                                "drop rows": "drop", "leave": "none"}[miss_num],
            "missing_text": {"most common": "mode", "constant 'Unknown'": "constant",
                             "drop rows": "drop", "leave": "none"}[miss_txt],
        }
        with st.spinner("Preparing your data…"):
            step = transform.select_columns(df, work_cols)
            step = transform.apply_filters(step, filters)
            for cv in conversions:
                if cv["kind"] == "time":
                    step = transform.convert_time(step, cv["col"], cv["fu"],
                                                  cv["tu"], cv.get("new"))
                else:
                    step = transform.scale_column(step, cv["col"], cv["factor"],
                                                  cv.get("new"))

            # ---- Smart sanitisation steps (before main cleaning) ----
            sanitise_log = []
            if do_special:
                step, n_chars = cleaning.strip_special_chars(step)
                if n_chars:
                    sanitise_log.append(f"Stripped special chars from {n_chars} cells")
            if do_spelling:
                step, spell_fixes = cleaning.fix_spelling_in_categories(step)
                total_fixes = sum(len(v) for v in spell_fixes.values())
                if total_fixes:
                    sanitise_log.append(f"Fixed {total_fixes} spelling variant(s) "
                                        f"across {len(spell_fixes)} column(s)")
            # Apply confirmed column renames
            confirmed_renames = st.session_state.get("_confirmed_renames", {})
            if do_abbreviations and confirmed_renames:
                step = cleaning.apply_column_renames(step, confirmed_renames)
                sanitise_log.append(f"Renamed {len(confirmed_renames)} column(s)")

            # Apply confirmed value decodings (1=Male, 2=Female, etc.)
            confirmed_decode = st.session_state.get("_confirmed_decode", {})
            if confirmed_decode:
                step = cleaning.apply_value_decoding(step, confirmed_decode)
                total_decoded = sum(len(v) for v in confirmed_decode.values())
                sanitise_log.append(f"Decoded {total_decoded} value(s) across "
                                    f"{len(confirmed_decode)} column(s)")

            cleaned, smry = cleaning.clean_custom(step, opts)
            st.session_state.clean_df = cleaned
            if sanitise_log:
                smry["sanitise"] = sanitise_log
            log.info("Prepared data: %s", smry)
        if sanitise_log:
            for msg in sanitise_log:
                st.toast(f"✓ {msg}", icon="🧹")
        st.toast("✓ Data prepared — analysis unlocked!", icon="✅")
        st.rerun()

    # ---- Before / after comparison ----
    if st.session_state.clean_df is not None:
        cleaned = st.session_state.clean_df
        before = quality.health_score(df)["score"]
        after = quality.health_score(cleaned)["score"]
        st.divider()
        st.markdown("### Before → After")
        C.kpi_row([
            ("Score Before", f"{before}", "health /100"),
            ("Score After", f"{after}", "health /100"),
            ("Improvement", f"+{round(after - before, 1)}", "points gained"),
        ])
        st.write("")
        m1, m2, m3 = st.columns(3)
        m1.metric("Rows", f"{len(cleaned):,}", f"{len(cleaned) - len(df):,}")
        m2.metric("Columns", f"{cleaned.shape[1]}", f"{cleaned.shape[1] - df.shape[1]}")
        miss_delta = int(cleaned.isna().sum().sum() - df.isna().sum().sum())
        m3.metric("Missing cells", f"{int(cleaned.isna().sum().sum()):,}",
                  f"{miss_delta:,}", delta_color="inverse")
        c1, c2 = st.columns(2)
        c1.markdown("#### Original")
        c1.markdown(C.data_table(df.head(50)), unsafe_allow_html=True)
        c2.markdown("#### Prepared")
        c2.markdown(C.data_table(cleaned.head(50)), unsafe_allow_html=True)


def pivot_view(df):
    st.markdown("## 📊 Pivot Table")
    st.caption("Summarise your data — pick what to group by and which measure to total.")
    num = df.select_dtypes("number").columns.tolist()
    cat = [c for c in df.columns if c not in num]
    if not num:
        st.info("Need at least one numeric column to aggregate.")
        return
    c1, c2 = st.columns(2)
    index = c1.multiselect("Rows (group by)", list(df.columns),
                           default=(cat[:1] or list(df.columns)[:1]))
    columns = c2.selectbox("Split into columns by (optional)", ["None"] + cat)
    c3, c4 = st.columns(2)
    values = c3.selectbox("Measure (numeric)", num)
    agg = c4.selectbox("Aggregation", ["sum", "mean", "count", "max", "min", "median"])
    if not index:
        st.info("Pick at least one row field to group by.")
        return
    pt = transform.pivot(df, index, columns, values, agg)
    if pt.empty:
        st.info("No result — check your selections.")
        return
    st.markdown("#### Result")
    st.markdown(C.data_table(pt, max_rows=500), unsafe_allow_html=True)
    st.download_button("⬇️ Download pivot (CSV)", pt.to_csv(index=False).encode(),
                       "pivot.csv", "text/csv")
    if len(index) == 1 and columns == "None" and len(pt) <= 30:
        st.plotly_chart(
            charts.bar(pt, index[0], values, dark(),
                       title=f"{agg.title()} of {values} by {index[0]}"),
            use_container_width=True)


def forecast_view(df):
    st.markdown("## 🔮 Forecast & Trend")
    st.caption("Project a numeric measure forward in time with a trend line and a "
               "likely-range band.")
    num = df.select_dtypes("number").columns.tolist()
    date_cols = eda.detect_datetime_cols(df)
    if not num:
        st.info("Need a numeric column to forecast.")
        return
    if not date_cols:
        st.info("No date/time column was detected, so a time-based forecast isn't "
                "possible. Make sure your dataset includes a date column.")
        return
    c1, c2, c3 = st.columns(3)
    dcol = c1.selectbox("Date column", date_cols)
    vcol = c2.selectbox("Measure to forecast", num)
    freq = c3.selectbox("Group by", ["Daily", "Weekly", "Monthly", "Quarterly", "Yearly"],
                        index=2)
    c4, c5 = st.columns(2)
    agg = c4.selectbox("Aggregate per period", ["sum", "mean"])
    periods = c5.slider("Periods to project", 1, 24, 6)

    res = forecast.forecast(df, dcol, vcol, periods, freq, agg)
    if not res:
        st.warning("Not enough data to build a forecast (need at least 4 periods).")
        return
    st.plotly_chart(
        charts.forecast_chart(res["data"], dcol, vcol, dark(),
                              title=f"{vcol} — actual & {periods}-period forecast"),
        use_container_width=True)
    chg = res["proj_change_pct"]
    mape = res.get("backtest_mape")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Latest actual", f"{res['last_actual']:,.1f}")
    k2.metric(f"Projected (+{periods})", f"{res['final_forecast']:,.1f}",
              f"{chg:+.1f}%" if chg is not None else None)
    k3.metric("Trend", res["trend"].title())
    # Back-test accuracy = honesty: how far off the model was on recent history
    if mape is not None:
        acc = max(0.0, 100 - mape)
        k4.metric("Back-test accuracy", f"{acc:.0f}%",
                  help="Average accuracy when this model predicted the most recent "
                       f"{res['backtest_periods']} period(s) it had NOT seen. "
                       "Higher is better.")
    else:
        k4.metric("Back-test accuracy", "—",
                  help="Not enough history to back-test reliably.")

    st.markdown(C.glass(
        f"The <b>{vcol}</b> trend is <b>{res['trend']}</b>. Based on the pattern so far, "
        f"it is projected to reach about <b>{res['final_forecast']:,.1f}</b> in "
        f"{periods} {freq.lower()} period(s)"
        + (f", a change of <b>{chg:+.1f}%</b> from the latest value. "
           if chg is not None else ". ")
        + "The shaded band is the likely range, and it widens further out because "
        + "uncertainty grows with distance."),
        unsafe_allow_html=True)

    # transparency about the method and its limits
    seasonal_note = (f"It also models a repeating <b>{res['season_len']}-period "
                     f"seasonal pattern</b>." if res["seasonal"]
                     else "There isn't enough history for a seasonal pattern, so only "
                     "the overall trend is used.")
    bt = (f"On a back-test it predicted the last {res['backtest_periods']} period(s) "
          f"with about <b>{mape:.0f}% average error</b>. " if mape is not None
          else "There wasn't enough history to back-test it. ")
    with st.expander("ℹ️ How this forecast works & how far to trust it"):
        st.markdown(
            f"**Method:** {res['model']}. {seasonal_note}<br>"
            f"**Track record:** {bt}<br>"
            "**Treat it as a guide, not a guarantee.** It assumes the recent pattern "
            "continues and can't know about future events (promotions, shocks, policy "
            "changes). The further out you project, the less certain it is — which is "
            "why the band widens. For high-stakes decisions, pair it with your own "
            "judgement.", unsafe_allow_html=True)

    # ---- Optional AI predictive analysis ----
    if _ai_ready():
        if st.button("🤖 AI predictive analysis", type="primary"):
            chg_txt = (f"{chg:+.1f}%" if chg is not None else "n/a")
            seas_txt = (f"yes, a {res['season_len']}-period cycle"
                        if res["seasonal"] else "none detected")
            mape_txt = (f"{mape:.0f}% average error over the last "
                        f"{res['backtest_periods']} periods"
                        if mape is not None else "not available")
            facts = (
                f"Measure: {vcol}, aggregated by {agg} per {freq} period.\n"
                f"Trend: {res['trend']} (slope {res['slope']:.2f} per period).\n"
                f"Seasonality: {seas_txt}.\n"
                f"Historical average: {res['hist_avg']:.1f}.\n"
                f"Latest actual value: {res['last_actual']:.1f}.\n"
                f"Projected value after {periods} period(s): "
                f"{res['final_forecast']:.1f} ({chg_txt} change).\n"
                f"Back-test accuracy: {mape_txt}.")
            with st.spinner("Analysing the forecast with AI…"):
                txt = ai_assist.write_forecast_analysis(facts, audience=_ai_audience(df))
            if txt:
                st.markdown(C.glass(txt), unsafe_allow_html=True)
            else:
                st.warning("AI request didn't go through — check your key in AI "
                           "Assist settings.")


def ml_view(df):
    st.markdown("## 🧠 Machine Learning")
    st.caption("Pick what you want to predict. The app trains several models behind "
               "the scenes and tells you the best one for your data — then you can "
               "make predictions with it.")

    cols = list(df.columns)
    target = st.selectbox("🎯 What do you want to predict? (target column)", cols)
    feat_opts = [c for c in cols if c != target]
    features = st.multiselect("Columns to use as inputs", feat_opts,
                              default=feat_opts)

    st.markdown("##### Training settings")
    sc1, sc2 = st.columns(2)
    train_pct = sc1.slider("Training data %", 50, 90, 80, 5,
                           help="The rest is held out as a test set the model never "
                                "sees during training.")
    cv_folds = sc2.slider("Cross-validation folds", 2, 10, 5,
                          help="How many times the training data is split to compare "
                               "models. More = more thorough but slower.")
    sc1.caption(f"Train on **{train_pct}%**, test on **{100 - train_pct}%**")

    if st.button("🔮 Find the best model", type="primary", use_container_width=True):
        with st.spinner("Training and comparing models…"):
            st.session_state["automl_result"] = automl.run(
                df, target, features,
                test_size=(100 - train_pct) / 100, cv_folds=cv_folds)
            st.session_state.pop("ml_ai_analysis", None)

    res = st.session_state.get("automl_result")
    if not res:
        return
    if res.get("error"):
        st.warning(res["error"])
        return

    best = res["best"]
    is_clf = res["metric"] == "accuracy"
    score_txt = f"{best['score'] * 100:.1f}%" if is_clf else f"{best['score']:.3f}"
    ts = res.get("test_score")
    test_txt = (f"{ts * 100:.1f}%" if is_clf else f"{ts:.3f}") if ts is not None else None
    st.markdown(C.glass(
        f"<h3 style='margin:0'>🏆 Best model: {best['model']}</h3>"
        f"<p style='margin:8px 0 0; line-height:1.6'>This is a "
        f"<b>{res['task']}</b> problem. <b>{best['model']}</b> performed best, "
        f"scoring <b>{res['metric_label']} = {score_txt}</b> in "
        f"{res['folds']}-fold cross-validation"
        + (f", and <b>{test_txt}</b> on the held-out test set "
           f"({res.get('n_test', 0):,} unseen rows)."
           if test_txt is not None else ".")
        + f" Trained on {res.get('n_train', 0):,} rows.</p>"),
        unsafe_allow_html=True)
    st.caption("Accuracy = how often it predicts the right category (higher is better)."
               if is_clf else
               "R² = how well predictions match reality, from 0 (poor) to 1 (perfect).")

    # ---- leaderboard ----
    st.markdown("#### Model leaderboard")
    lb = pd.DataFrame(res["leaderboard"])
    lb["Score"] = lb["score"].map(
        lambda v: f"{v * 100:.1f}%" if is_clf else f"{v:.3f}")
    lb["± variation"] = lb["std"].map(lambda v: f"{v:.3f}")
    st.markdown(C.data_table(lb[["model", "Score", "± variation"]]
                             .rename(columns={"model": "Model"})),
                unsafe_allow_html=True)

    # ---- feature importance ----
    imp = res.get("importance")
    if imp is not None and not imp.empty:
        st.markdown("#### What drives the prediction")
        impd = imp.copy()
        impd["importance"] = (impd["importance"] * 100).round(1)
        st.plotly_chart(
            charts.bar(impd.head(12), "feature", "importance", dark(),
                       title="Most influential columns (% of importance)"),
            use_container_width=True)

        # Inline explanation right under the chart
        top5 = impd.head(5)
        bullets = "".join(
            f"<li style='margin:7px 0; line-height:1.6'>"
            f"<b>{r.feature}</b> — <b>{r.importance:.1f}%</b> of model weight"
            f"{' · the dominant signal' if i == 0 else ''}"
            f"{' · secondary driver' if i == 1 else ''}"
            f"</li>"
            for i, r in enumerate(top5.itertuples()))
        remainder = max(0.0, round(100 - float(top5["importance"].sum()), 1))
        st.markdown(
            f"<div class='glass' style='padding:14px 20px; margin-top:-6px'>"
            f"<b>Top {len(top5)} features explain "
            f"{100 - remainder:.1f}% of what the model learns.</b> "
            f"The remaining {remainder:.1f}% is spread across "
            f"{max(0, len(impd) - len(top5))} other column(s)."
            f"<ul style='margin:10px 0 0 0; padding-left:18px'>{bullets}</ul>"
            f"<p style='margin:10px 0 0; font-size:.87rem; color:var(--muted)'>"
            f"A column with high importance doesn't prove it <em>causes</em> the outcome "
            f"— it means the model leans on it heavily. Always pair with domain knowledge.</p>"
            f"</div>",
            unsafe_allow_html=True)

    # ---- analysis (right under feature importance) ----
    st.markdown("#### 📋 Analysis")
    st.markdown(C.glass(automl.explain(res)), unsafe_allow_html=True)
    if _ai_ready():
        if st.button("🤖 Write a deeper AI analysis", use_container_width=True):
            facts = automl.explain(res).replace("<b>", "").replace("</b>", "")
            facts += "\nLeaderboard: " + ", ".join(
                f"{r['model']} = {r['score']:.3f}" for r in res["leaderboard"])
            with st.spinner("Writing analysis with AI…"):
                st.session_state["ml_ai_analysis"] = ai_assist.write_ml_analysis(
                    facts, audience=_ai_audience(df)) or ""
        if st.session_state.get("ml_ai_analysis"):
            st.markdown(
                "<div class='glass' style='padding:14px 18px; margin-bottom:4px'>"
                "<b>🤖 AI Analysis</b></div>",
                unsafe_allow_html=True)
            st.markdown(st.session_state["ml_ai_analysis"])

    # ---- ML Visualisations (tabbed) ----
    _ml_visualizations(df, res)

    # ---- add ML results to the report ----
    if st.button("➕ Add these ML results to the report", use_container_width=True):
        import struct

        def _png_aspect(raw):
            try:
                w = struct.unpack(">I", raw[16:20])[0]
                h = struct.unpack(">I", raw[20:24])[0]
                return h / w
            except Exception:
                return 0.6

        # Feature-importance chart (polished horizontal bar)
        png, aspect = None, 0.6
        fi_summary = ""
        if imp is not None and not imp.empty:
            impd2 = imp.copy()
            impd2["importance"] = (impd2["importance"] * 100).round(1)
            try:
                png = chart_image.render_ml_importance(impd2.head(12))
                if png:
                    aspect = _png_aspect(png)
            except Exception:
                png = None
            # Build plain-text feature-importance summary for the PDF
            top5 = impd2.head(5)
            remainder = max(0.0, round(100 - float(top5["importance"].sum()), 1))
            lines = [f"{r.feature} ({r.importance:.1f}%)"
                     for r in top5.itertuples()]
            fi_summary = (
                f"The top {len(top5)} features — "
                + ", ".join(lines)
                + f" — account for {100 - remainder:.1f}% of what the model learns. "
                f"The remaining {remainder:.1f}% is spread across "
                f"{max(0, len(impd2) - len(top5))} other column(s). "
                "High importance means the model leans heavily on that column, "
                "but does not prove causation — always pair with domain knowledge."
            )

        # Model-comparison chart (polished horizontal bar)
        comp_png, comp_aspect = None, 0.55
        try:
            comp_png = chart_image.render_ml_comparison(
                res["leaderboard"], res["metric_label"],
                best["model"], is_clf)
            if comp_png:
                comp_aspect = _png_aspect(comp_png)
        except Exception:
            comp_png = None

        st.session_state["report_ml"] = {
            "best": best["model"], "task": res["task"],
            "metric_label": res["metric_label"], "metric": res["metric"],
            "score": score_txt, "leaderboard": res["leaderboard"],
            "target": res["target"],
            "narrative": st.session_state.get("ml_ai_analysis") or automl.explain(res),
            "png": png, "aspect": aspect,
            "fi_summary": fi_summary,
            "comp_png": comp_png, "comp_aspect": comp_aspect,
        }
        st.toast("✓ ML results added to the report", icon="✅")
        st.success("Added! A Machine Learning section will appear in your PDF "
                   "(Export → Build PDF Report).")
    if st.session_state.get("report_ml"):
        st.caption("📋 ML results are queued for the report.")

    # ---- live prediction ----
    st.markdown("#### Try a prediction")
    st.caption("Enter values and the best model predicts the result.")
    with st.form("ml_predict"):
        vals, fc = {}, st.columns(2)
        for i, f in enumerate(res["features"]):
            c = fc[i % 2]
            if pd.api.types.is_numeric_dtype(df[f]):
                med = df[f].median()
                vals[f] = c.number_input(f, value=float(med) if pd.notna(med) else 0.0)
            else:
                opts = sorted(df[f].dropna().astype(str).unique().tolist())
                vals[f] = c.selectbox(f, opts) if opts else c.text_input(f)
        go = st.form_submit_button("Predict", type="primary")
    if go:
        try:
            pred = automl.predict_one(res["fitted"], res["features"], vals)
            if is_clf:
                st.success(f"Predicted **{res['target']}** = **{pred}**")
            else:
                st.success(f"Predicted **{res['target']}** ≈ **{float(pred):,.2f}**")
        except Exception as e:  # noqa
            st.error(f"Could not predict: {e}")


def _ml_plot_ai_explain(plot_name: str, facts: str):
    """Render an AI explanation button + bullet-point result for a given ML plot."""
    if not _ai_ready():
        return
    key = f"ml_plot_ai_{plot_name.replace(' ', '_')}"
    if st.button("🤖 Explain this chart", key=f"btn_{key}", use_container_width=True):
        with st.spinner("Writing AI explanation…"):
            txt = ai_assist.write_ml_plot_explanation(plot_name, facts)
        st.session_state[key] = txt or ""
    if st.session_state.get(key):
        st.markdown(
            "<div class='glass' style='margin-top:10px; padding:14px 18px'>"
            "<b>🤖 AI Explanation</b></div>",
            unsafe_allow_html=True)
        st.markdown(st.session_state[key])


def _ml_visualizations(df: "pd.DataFrame", res: dict):
    """Tabbed ML visualisation panel — rendered inside ml_view() after model runs."""
    import numpy as np
    import plotly.graph_objects as go
    import plotly.express as px

    is_clf = res["metric"] == "accuracy"
    target  = res["target"]
    features = res["features"]
    X_te    = res.get("X_te")
    y_te    = res.get("y_te")
    y_pred  = res.get("y_pred_te")
    y_proba = res.get("y_proba_te")
    y_tr    = res.get("y_tr")
    y_pred_tr = res.get("y_pred_tr")
    classes = res.get("classes") or []
    imp     = res.get("importance")
    board   = res.get("leaderboard", [])

    st.markdown("---")
    st.markdown("### 📊 Model Visualizations")
    st.caption("Choose a tab to explore your model and data from every angle. "
               "Each chart has an AI explanation button below it.")

    # Build tab list dynamically
    common_tabs = [
        "📋 Dataset",
        "❓ Missing Values",
        "🔗 Correlation",
        "📊 Feature Importance",
        "🏆 Model Comparison",
    ]
    clf_tabs  = ["🧩 Confusion Matrix", "📈 ROC Curve", "🎯 Precision-Recall",
                 "🔵 Actual vs Predicted"]
    reg_tabs  = ["🔵 Actual vs Predicted", "📉 Residuals"]
    all_tabs  = common_tabs + (clf_tabs if is_clf else reg_tabs)
    tabs = st.tabs(all_tabs)

    # ── 0  Dataset Overview ──────────────────────────────────────────────
    with tabs[0]:
        st.markdown("#### Dataset Overview")
        num_cols  = df.select_dtypes("number").columns.tolist()
        cat_cols  = [c for c in df.columns if c not in num_cols]
        total_mis = int(df.isna().sum().sum())
        st.markdown(
            f"<div class='glass' style='padding:14px 18px; margin-bottom:12px'>"
            f"<b>{len(df):,} rows · {df.shape[1]} columns</b> &nbsp;|&nbsp; "
            f"{len(num_cols)} numeric · {len(cat_cols)} categorical &nbsp;|&nbsp; "
            f"{total_mis:,} missing cells &nbsp;|&nbsp; "
            f"Target: <b>{target}</b> ({'Classification' if is_clf else 'Regression'})"
            f"</div>", unsafe_allow_html=True)

        # Target distribution
        if is_clf:
            vc = df[target].value_counts().reset_index()
            vc.columns = [target, "Count"]
            fig = px.bar(vc, x=target, y="Count", color=target,
                         title=f"Target distribution — {target}",
                         color_discrete_sequence=charts.SEQ)
            fig = charts._style(fig, height=350, dark=False)
            st.plotly_chart(fig, use_container_width=True)
            facts = (f"Target column '{target}' has {vc.shape[0]} classes. "
                     f"Distribution: {vc.to_string(index=False)}")
        else:
            fig = px.histogram(df[target].dropna(), x=target, nbins=30,
                               title=f"Target distribution — {target}",
                               color_discrete_sequence=[charts.SEQ[0]])
            fig = charts._style(fig, height=350, dark=False)
            st.plotly_chart(fig, use_container_width=True)
            s = df[target].dropna().describe()
            facts = (f"Target column '{target}' is numeric. "
                     f"Mean={s['mean']:.2f}, Std={s['std']:.2f}, "
                     f"Min={s['min']:.2f}, Max={s['max']:.2f}.")

        _ml_plot_ai_explain("Dataset Overview", facts)

    # ── 1  Missing Values ────────────────────────────────────────────────
    with tabs[1]:
        st.markdown("#### Missing Values by Column")
        miss = df.isna().sum()
        miss = miss[miss > 0].sort_values(ascending=False)
        if miss.empty:
            st.success("✅ No missing values found in this dataset.")
            facts = "The dataset has zero missing values across all columns."
        else:
            pct = (miss / len(df) * 100).round(1)
            mdf = pd.DataFrame({"Column": miss.index, "Missing": miss.values,
                                 "Pct": pct.values})
            fig = go.Figure(go.Bar(
                x=mdf["Column"], y=mdf["Pct"],
                text=[f"{v:.1f}%" for v in mdf["Pct"]],
                textposition="outside",
                marker_color=charts.SEQ[4]))
            fig.update_layout(title="Missing values (% of rows)",
                              xaxis_title="Column", yaxis_title="% Missing",
                              yaxis=dict(range=[0, min(100, pct.max() * 1.25)]))
            fig = charts._style(fig, height=380, dark=False)
            st.plotly_chart(fig, use_container_width=True)
            facts = (f"Columns with missing values: "
                     + ", ".join(f"{r.Column} ({r.Pct}%)" for r in mdf.itertuples())
                     + f". Total missing cells: {miss.sum():,}.")
        _ml_plot_ai_explain("Missing Values", facts)

    # ── 2  Correlation Matrix ────────────────────────────────────────────
    with tabs[2]:
        st.markdown("#### Correlation Matrix")
        corr = eda.correlation(df)
        if corr.empty:
            st.info("Need at least 2 numeric columns for correlation.")
            facts = "Not enough numeric columns to compute a correlation matrix."
        else:
            st.plotly_chart(charts.heatmap(corr, dark()), use_container_width=True)
            flat = (corr.where(np.triu(np.ones(corr.shape), k=1).astype(bool))
                       .stack().sort_values(key=abs, ascending=False))
            top = flat.head(5)
            facts = ("Correlation matrix of numeric features. "
                     "Top 5 pairs (|r|): "
                     + "; ".join(f"{a}↔{b} r={v:.2f}" for (a, b), v in top.items()))
        _ml_plot_ai_explain("Correlation Matrix", facts)

    # ── 3  Feature Importance ────────────────────────────────────────────
    with tabs[3]:
        st.markdown("#### Feature Importance")
        if imp is None or imp.empty:
            st.info("Feature importance not available for this model.")
            facts = "Feature importance is not available for the selected model type."
        else:
            impd = imp.copy()
            impd["importance"] = (impd["importance"] * 100).round(1)
            fig = px.bar(impd.head(15), x="importance", y="feature",
                         orientation="h",
                         title=f"Most influential features (% importance)",
                         color="importance",
                         color_continuous_scale=[[0, charts.SEQ[5]],
                                                 [0.5, charts.SEQ[0]],
                                                 [1, charts.SEQ[6]]])
            fig.update_layout(yaxis=dict(autorange="reversed"),
                              coloraxis_showscale=False)
            fig = charts._style(fig, height=420, dark=False)
            st.plotly_chart(fig, use_container_width=True)
            top3 = impd.head(3)
            facts = (f"Top features driving '{target}': "
                     + ", ".join(f"{r.feature} ({r.importance:.1f}%)"
                                 for r in top3.itertuples())
                     + f". Model: {res['best']['model']}.")
        _ml_plot_ai_explain("Feature Importance", facts)

    # ── 4  Model Comparison ──────────────────────────────────────────────
    with tabs[4]:
        st.markdown("#### Model Comparison")
        if not board:
            st.info("No leaderboard data available.")
        else:
            bdf = pd.DataFrame(board)
            metric_lbl = res["metric_label"]
            is_acc = res["metric"] == "accuracy"
            bdf["Score_disp"] = bdf["score"].map(
                lambda v: v * 100 if is_acc else v)
            bdf = bdf.sort_values("Score_disp", ascending=True)
            colors = [charts.SEQ[0] if m == res["best"]["model"] else charts.SEQ[2]
                      for m in bdf["model"]]
            fig = go.Figure(go.Bar(
                x=bdf["Score_disp"], y=bdf["model"],
                orientation="h",
                text=[f"{'%.1f%%' % v if is_acc else '%.3f' % v}"
                      for v in bdf["Score_disp"]],
                textposition="outside",
                error_x=dict(type="data",
                             array=(bdf["std"] * 100 if is_acc else bdf["std"]).tolist(),
                             visible=True),
                marker_color=colors))
            fig.update_layout(
                title=f"Model comparison — {metric_lbl}",
                xaxis_title=(f"{metric_lbl} (%)" if is_acc else metric_lbl),
                yaxis_title="Model")
            fig = charts._style(fig, height=380, dark=False)
            st.plotly_chart(fig, use_container_width=True)
            facts = (f"Model comparison by {metric_lbl}. "
                     + " | ".join(
                         f"{r.model}: {'%.1f%%' % r.Score_disp if is_acc else '%.3f' % r.Score_disp}"
                         f" ±{'%.1f%%' % (r['std']*100) if is_acc else '%.3f' % r['std']}"
                         for _, r in bdf.sort_values("Score_disp", ascending=False).iterrows())
                     + f". Winner: {res['best']['model']}.")
        _ml_plot_ai_explain("Model Comparison", facts if board else "No leaderboard data.")

    # ── Classification-only tabs ─────────────────────────────────────────
    if is_clf:

        # ── 5  Confusion Matrix ──────────────────────────────────────────
        with tabs[5]:
            st.markdown("#### Confusion Matrix")
            if y_te is None or y_pred is None:
                st.info("No test predictions available.")
            else:
                from sklearn.metrics import confusion_matrix
                cm = confusion_matrix(y_te, y_pred, labels=classes)
                fig = px.imshow(cm, x=[str(c) for c in classes],
                                y=[str(c) for c in classes],
                                labels=dict(x="Predicted", y="Actual",
                                            color="Count"),
                                title="Confusion Matrix — test set",
                                text_auto=True,
                                color_continuous_scale="Blues")
                fig.update_layout(xaxis_title="Predicted label",
                                  yaxis_title="Actual label")
                fig = charts._style(fig, height=420, dark=False)
                st.plotly_chart(fig, use_container_width=True)
                correct = int(np.diag(cm).sum())
                total   = int(cm.sum())
                facts   = (f"Confusion matrix on {total} test rows. "
                           f"Correct: {correct} ({correct/total*100:.1f}%). "
                           f"Classes: {classes}. "
                           f"Matrix rows=Actual, cols=Predicted.")
            _ml_plot_ai_explain("Confusion Matrix", facts if y_te is not None else "No test data.")

        # ── 6  ROC Curve ─────────────────────────────────────────────────
        with tabs[6]:
            st.markdown("#### ROC Curve")
            if y_te is None or y_proba is None:
                st.info("ROC curve requires probability predictions. "
                        "The selected model may not support probabilities.")
                facts = "ROC curve not available — model does not output probabilities."
            else:
                from sklearn.metrics import roc_curve, auc
                from sklearn.preprocessing import label_binarize
                n_cls = len(classes)
                fig = go.Figure()
                if n_cls == 2:
                    fpr, tpr, _ = roc_curve(
                        y_te, y_proba[:, 1], pos_label=classes[1])
                    roc_auc = auc(fpr, tpr)
                    fig.add_trace(go.Scatter(
                        x=fpr, y=tpr, mode="lines",
                        name=f"AUC = {roc_auc:.3f}",
                        line=dict(color=charts.SEQ[0], width=2.5)))
                    facts = (f"Binary ROC curve. AUC = {roc_auc:.3f}. "
                             f"Positive class: {classes[1]}. "
                             f"AUC > 0.9 is excellent; > 0.7 acceptable; 0.5 = random.")
                else:
                    y_bin = label_binarize(y_te, classes=classes)
                    all_facts = []
                    for i, cls in enumerate(classes):
                        fpr, tpr, _ = roc_curve(y_bin[:, i], y_proba[:, i])
                        roc_auc = auc(fpr, tpr)
                        fig.add_trace(go.Scatter(
                            x=fpr, y=tpr, mode="lines",
                            name=f"{cls} (AUC={roc_auc:.2f})",
                            line=dict(color=charts.SEQ[i % len(charts.SEQ)], width=2)))
                        all_facts.append(f"{cls} AUC={roc_auc:.3f}")
                    facts = (f"Multi-class ROC. Per-class AUC: {'; '.join(all_facts)}. "
                             "AUC > 0.9 is excellent.")
                # Random baseline
                fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines",
                                         name="Random (AUC=0.5)",
                                         line=dict(dash="dash",
                                                   color="grey", width=1.5)))
                fig.update_layout(title="ROC Curve — test set",
                                  xaxis_title="False Positive Rate",
                                  yaxis_title="True Positive Rate",
                                  xaxis=dict(range=[0, 1]),
                                  yaxis=dict(range=[0, 1.02]))
                fig = charts._style(fig, height=420, dark=False)
                st.plotly_chart(fig, use_container_width=True)
            _ml_plot_ai_explain("ROC Curve", facts)

        # ── 7  Precision-Recall ──────────────────────────────────────────
        with tabs[7]:
            st.markdown("#### Precision-Recall Curve")
            if y_te is None or y_proba is None:
                st.info("Precision-Recall curve requires probability predictions.")
                facts = "Precision-Recall curve not available."
            else:
                from sklearn.metrics import precision_recall_curve, average_precision_score
                from sklearn.preprocessing import label_binarize
                n_cls = len(classes)
                fig = go.Figure()
                if n_cls == 2:
                    prec, rec, _ = precision_recall_curve(
                        y_te, y_proba[:, 1], pos_label=classes[1])
                    ap = average_precision_score(
                        y_te, y_proba[:, 1], pos_label=classes[1])
                    fig.add_trace(go.Scatter(x=rec, y=prec, mode="lines",
                                             name=f"AP = {ap:.3f}",
                                             line=dict(color=charts.SEQ[1], width=2.5)))
                    facts = (f"Binary Precision-Recall curve. "
                             f"Average Precision = {ap:.3f}. "
                             "Higher AP = better. Useful when classes are imbalanced.")
                else:
                    y_bin = label_binarize(y_te, classes=classes)
                    all_facts = []
                    for i, cls in enumerate(classes):
                        prec, rec, _ = precision_recall_curve(y_bin[:, i], y_proba[:, i])
                        ap = average_precision_score(y_bin[:, i], y_proba[:, i])
                        fig.add_trace(go.Scatter(
                            x=rec, y=prec, mode="lines",
                            name=f"{cls} (AP={ap:.2f})",
                            line=dict(color=charts.SEQ[i % len(charts.SEQ)], width=2)))
                        all_facts.append(f"{cls} AP={ap:.3f}")
                    facts = (f"Multi-class Precision-Recall curves. "
                             f"Average Precision per class: {'; '.join(all_facts)}.")
                fig.update_layout(title="Precision-Recall Curve — test set",
                                  xaxis_title="Recall",
                                  yaxis_title="Precision",
                                  xaxis=dict(range=[0, 1]),
                                  yaxis=dict(range=[0, 1.05]))
                fig = charts._style(fig, height=420, dark=False)
                st.plotly_chart(fig, use_container_width=True)
            _ml_plot_ai_explain("Precision-Recall Curve", facts)

        # ── 8  Actual vs Predicted (classification) ──────────────────────
        with tabs[8]:
            st.markdown("#### Actual vs Predicted")
            if y_te is None or y_pred is None:
                st.info("No test predictions available.")
                facts = "No test predictions available."
            else:
                avp = pd.DataFrame({"Actual": y_te.astype(str).values,
                                    "Predicted": pd.Series(y_pred).astype(str).values})
                avp["Match"] = avp["Actual"] == avp["Predicted"]
                # Stacked count by class
                grp = avp.groupby(["Actual", "Predicted"]).size().reset_index(name="Count")
                fig = px.bar(grp, x="Actual", y="Count", color="Predicted",
                             title="Actual vs Predicted class counts — test set",
                             barmode="stack",
                             color_discrete_sequence=charts.SEQ)
                fig = charts._style(fig, height=400, dark=False)
                st.plotly_chart(fig, use_container_width=True)
                correct_n = int(avp["Match"].sum())
                total_n   = len(avp)
                facts = (f"Classification results on {total_n} test rows. "
                         f"Correct: {correct_n} ({correct_n/total_n*100:.1f}%). "
                         f"Bars show how each actual class was predicted.")
            _ml_plot_ai_explain("Actual vs Predicted", facts)

    # ── Regression-only tabs ─────────────────────────────────────────────
    else:

        # ── 5  Actual vs Predicted (regression) ──────────────────────────
        with tabs[5]:
            st.markdown("#### Actual vs Predicted")
            if y_te is None or y_pred is None:
                st.info("No test predictions available.")
                facts = "No test predictions available."
            else:
                avp_df = pd.DataFrame({"Actual": y_te.values,
                                       "Predicted": y_pred})
                r2v = float(np.corrcoef(avp_df["Actual"], avp_df["Predicted"])[0, 1] ** 2)
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=avp_df["Actual"], y=avp_df["Predicted"],
                    mode="markers",
                    marker=dict(color=charts.SEQ[0], opacity=0.6, size=6),
                    name="Predictions"))
                # Perfect line
                lo = float(avp_df["Actual"].min())
                hi = float(avp_df["Actual"].max())
                fig.add_trace(go.Scatter(
                    x=[lo, hi], y=[lo, hi], mode="lines",
                    line=dict(dash="dash", color="grey", width=1.5),
                    name="Perfect fit"))
                fig.update_layout(title="Actual vs Predicted — test set",
                                  xaxis_title=f"Actual {target}",
                                  yaxis_title=f"Predicted {target}")
                fig = charts._style(fig, height=420, dark=False)
                st.plotly_chart(fig, use_container_width=True)
                facts = (f"Scatter of actual vs predicted '{target}' on "
                         f"{len(avp_df)} test rows. "
                         f"R² = {r2v:.3f} "
                         f"(points near the dashed line = better predictions). "
                         f"Predicted range: "
                         f"{avp_df['Predicted'].min():.2f}–{avp_df['Predicted'].max():.2f}.")
            _ml_plot_ai_explain("Actual vs Predicted", facts)

        # ── 6  Residual Analysis ──────────────────────────────────────────
        with tabs[6]:
            st.markdown("#### Residual Analysis")
            if y_te is None or y_pred is None:
                st.info("No test predictions available.")
                facts = "No test predictions available."
            else:
                residuals = np.array(y_te.values, dtype=float) - np.array(y_pred, dtype=float)
                res_df = pd.DataFrame({"Predicted": y_pred,
                                       "Residual": residuals})
                c1, c2 = st.columns(2)
                with c1:
                    fig1 = go.Figure(go.Scatter(
                        x=res_df["Predicted"], y=res_df["Residual"],
                        mode="markers",
                        marker=dict(color=charts.SEQ[1], opacity=0.55, size=6),
                        name="Residual"))
                    fig1.add_hline(y=0, line_dash="dash",
                                   line_color="grey", line_width=1.5)
                    fig1.update_layout(title="Residuals vs Predicted",
                                       xaxis_title="Predicted",
                                       yaxis_title="Residual (Actual - Predicted)")
                    fig1 = charts._style(fig1, height=380, dark=False)
                    st.plotly_chart(fig1, use_container_width=True)
                with c2:
                    fig2 = px.histogram(res_df, x="Residual", nbins=30,
                                        title="Residual Distribution",
                                        color_discrete_sequence=[charts.SEQ[3]])
                    fig2 = charts._style(fig2, height=380, dark=False)
                    st.plotly_chart(fig2, use_container_width=True)
                mean_res = float(np.mean(residuals))
                std_res  = float(np.std(residuals))
                facts = (f"Residuals on {len(residuals)} test rows. "
                         f"Mean residual = {mean_res:.3f} (ideal: 0), "
                         f"Std = {std_res:.3f}. "
                         "Random scatter around zero = good model; "
                         "patterns in residuals suggest the model is missing something.")
            _ml_plot_ai_explain("Residual Analysis", facts)


def eda_view(df):
    st.markdown("## Exploratory Data Analysis")
    stats = eda.describe(df)
    if not stats.empty:
        st.markdown("#### Statistical Summary")
        st.dataframe(stats, use_container_width=True)

        # ---- AI explanation of the statistics (detailed, plain English) ----
        if _ai_ready():
            if st.button("🔍 Explain these statistics", type="primary"):
                facts = stats.round(3).to_csv(index=False)
                with st.spinner("Explaining, please wait…"):
                    txt = ai_assist.write_stats_explanation(facts)
                st.session_state["ai_stats"] = txt or ""
                if not txt:
                    st.warning("AI request didn't go through — check the AI Assist "
                               "settings in the sidebar.")
            if st.session_state.get("ai_stats"):
                st.markdown(
                    "<div class='glass insight-card fade-up'>"
                    "<h4>🤖 What these statistics mean</h4>"
                    f"<p style='line-height:1.7'>{st.session_state['ai_stats']}</p>"
                    "</div>", unsafe_allow_html=True)
        st.caption("Mean = average · Median = middle value · Std Dev = how spread out "
                   "· Skewness = lopsidedness · Kurtosis = how heavy the tails are.")

    corr = eda.correlation(df)
    if not corr.empty:
        st.markdown("#### Correlation Analysis")
        st.plotly_chart(charts.heatmap(corr, dark()), use_container_width=True)
        tops = eda.top_correlations(df, 3)
        for a, b, v in tops:
            st.markdown(C.glass(f"<b>{a}</b> ↔ <b>{b}</b> &nbsp; r = {v:.2f}"),
                        unsafe_allow_html=True)

    num = df.select_dtypes("number").columns.tolist()
    if num:
        st.markdown("#### Distribution Analysis")
        col = st.selectbox("Select numeric column", num)
        c1, c2 = st.columns(2)
        c1.plotly_chart(charts.histogram(df, col, dark()), use_container_width=True)
        c2.plotly_chart(charts.box(df, col, dark()), use_container_width=True)

    cats = eda.category_summary(df)
    if cats:
        st.markdown("#### Category Analysis")
        cname = st.selectbox("Select category column", list(cats.keys()))
        vc = cats[cname].reset_index()
        vc.columns = [cname, "Count"]
        st.plotly_chart(charts.bar(vc, x=cname, y="Count", dark=dark(),
                                   title=f"Top categories in {cname}"),
                        use_container_width=True)


def dashboard_charts(df):
    st.markdown("## Interactive Dashboard")
    cta1, cta2 = st.columns([3, 1])
    cta1.caption("Quick charts below. For full control over axes, filtering, "
                 "sorting and comparison, open the Chart Studio →")
    if cta2.button("🔍 Open Chart Studio", use_container_width=True, type="primary"):
        st.session_state.studio = True
        st.rerun()

    num = df.select_dtypes("number").columns.tolist()
    cat = [c for c in df.columns if df[c].nunique() <= 30 and c not in num]
    date_cols = eda.detect_datetime_cols(df)

    ctype = st.selectbox("Chart type", ["Bar", "Line", "Scatter", "Pie",
                                        "Treemap", "Boxplot", "Heatmap"])
    try:
        cols = list(df.columns)
        if ctype == "Bar":
            x = st.selectbox("Group by", cols)
            ys = st.multiselect("Compare value(s)", cols, default=(num[:1] or cols[:1]))
            agg_func = st.selectbox("Summarize using", ["mean", "sum", "count", "max", "min"])
            if ys:
                tmp = df.copy()
                if agg_func != "count":
                    for yy in ys:
                        if not pd.api.types.is_numeric_dtype(tmp[yy]):
                            tmp[yy] = pd.to_numeric(tmp[yy], errors="coerce")
                agg = getattr(tmp.groupby(x)[ys], agg_func)().reset_index()
                st.plotly_chart(
                    charts.bar(agg, x, ys if len(ys) > 1 else ys[0], dark(),
                               title=f"{agg_func.title()} of {', '.join(ys)} by {x}"),
                    use_container_width=True)
            else:
                st.info("Pick at least one value column to compare.")
        elif ctype == "Line":
            x = st.selectbox("X axis", cols)
            ys = st.multiselect("Compare value(s)", cols, default=(num[:1] or cols[:1]))
            if ys:
                if x in date_cols:
                    tmp = df.copy()
                    for yy in ys:
                        tmp[yy] = pd.to_numeric(tmp[yy], errors="coerce")
                    merged = None
                    for yy in ys:
                        ts = eda.timeseries(tmp, x, yy)[[x, yy]]
                        merged = ts if merged is None else merged.merge(ts, on=x, how="outer")
                    data = merged.sort_values(x)
                else:
                    data = df[[x] + ys].sort_values(x)
                st.plotly_chart(
                    charts.line(data, x, ys if len(ys) > 1 else ys[0], dark(),
                                title=f"{', '.join(ys)} over {x}"),
                    use_container_width=True)
            else:
                st.info("Pick at least one value column.")
        elif ctype == "Scatter" and len(cols) >= 2:
            c1, c2 = st.columns(2)
            x = c1.selectbox("X axis", cols)
            y = c2.selectbox("Y axis", cols, index=1)
            color = st.selectbox("Color by (optional)", ["None"] + cols)
            st.plotly_chart(charts.scatter(df, x, y,
                            None if color == "None" else color, dark=dark(),
                            title=f"{y} vs {x}"), use_container_width=True)
        elif ctype == "Pie":
            x = st.selectbox("Category", cols)
            st.plotly_chart(charts.pie(df[x].value_counts().head(8), dark(),
                            title=f"Share of {x}"), use_container_width=True)
        elif ctype == "Treemap":
            x = st.selectbox("Category", cols)
            st.plotly_chart(charts.treemap(df[x].value_counts().head(12), dark(),
                            title=f"{x} breakdown"), use_container_width=True)
        elif ctype == "Boxplot":
            ys = st.multiselect("Compare column(s)", cols, default=(num[:1] or cols[:1]))
            if ys:
                st.plotly_chart(charts.box(df, ys, dark()), use_container_width=True)
            else:
                st.info("Pick at least one column.")
        elif ctype == "Heatmap":
            corr = eda.correlation(df)
            if not corr.empty:
                st.plotly_chart(charts.heatmap(corr, dark()), use_container_width=True)
            else:
                st.info("Need at least 2 numeric columns.")
        else:
            st.info("Selected chart needs column types not present in this dataset.")
    except Exception as e:  # noqa
        log.exception("chart error")
        st.error(f"Could not render chart: {e}")


def chart_studio(df):
    """Full charting workspace with deep controls."""
    st.markdown("## 🔍 Chart Studio")
    st.caption("Build, compare, and export charts. Hover any chart for values, "
               "drag to zoom, and use the camera icon (top-right of the chart) "
               "to download a PNG.")
    st.divider()

    num = df.select_dtypes("number").columns.tolist()
    cat = [c for c in df.columns if df[c].nunique() <= 50 and c not in num]
    date_cols = eda.detect_datetime_cols(df)
    all_cols = list(df.columns)

    controls, canvas = st.columns([1, 2.6], gap="large")

    with controls:
        st.markdown("#### ⚙️ Chart Settings")
        ctype = st.selectbox("Chart type",
                             ["Bar", "Line", "Scatter", "Pie", "Treemap",
                              "Boxplot", "Histogram", "Heatmap"])

        height = st.slider("Chart height (px)", 360, 900, 540, 20)
        orientation = "v"
        agg_func = "mean"
        x = y = ys = color = None
        sort_desc = top_n = None

        if ctype == "Bar":
            x = st.selectbox("X axis — group by", all_cols)
            ys = st.multiselect("Y axis — compare values", all_cols,
                                default=(num[:1] or all_cols[:1]))
            agg_func = st.selectbox("Aggregate", ["mean", "sum", "count", "max", "min", "median"])
            orientation = "h" if st.toggle("Horizontal bars") else "v"
            sort_desc = st.radio("Sort by value", ["None", "High → Low", "Low → High"],
                                 horizontal=False)
            top_n = st.slider("Show top N groups", 3, 30, 10)
        elif ctype == "Line":
            x = st.selectbox("X axis", all_cols)
            ys = st.multiselect("Y axis — compare series", all_cols,
                                default=(num[:1] or all_cols[:1]))
        elif ctype == "Scatter":
            x = st.selectbox("X axis", all_cols)
            y = st.selectbox("Y axis", all_cols, index=min(1, len(all_cols) - 1))
            color = st.selectbox("Color by", ["None"] + all_cols)
            size = st.selectbox("Bubble size by", ["None"] + all_cols)
            trend = st.toggle("Show trend line")
        elif ctype in ("Pie", "Treemap"):
            x = st.selectbox("Category", all_cols)
            top_n = st.slider("Show top N", 3, 50, 8)
        elif ctype == "Boxplot":
            ys = st.multiselect("Columns to compare", all_cols, default=(num[:1] or all_cols[:1]))
        elif ctype == "Histogram":
            x = st.selectbox("Column", all_cols)

        show_table = st.checkbox("Show underlying data table", value=False)

    with canvas:
        try:
            fig = None
            table = None
            if ctype == "Bar" and x and ys:
                # coerce non-numeric measures to numbers for numeric aggregations
                tmp = df.copy()
                if agg_func != "count":
                    for yy in ys:
                        if not pd.api.types.is_numeric_dtype(tmp[yy]):
                            tmp[yy] = pd.to_numeric(tmp[yy], errors="coerce")
                agg = getattr(tmp.groupby(x)[ys], agg_func)().reset_index()
                if sort_desc and sort_desc != "None" and ys:
                    agg = agg.sort_values(ys[0], ascending=(sort_desc == "Low → High"))
                if top_n:
                    agg = agg.head(top_n)
                fig = charts.bar(agg, x, ys if len(ys) > 1 else ys[0], dark(),
                                 title=f"{agg_func.title()} of {', '.join(ys)} by {x}",
                                 height=height, orientation=orientation)
                table = agg
            elif ctype == "Line" and x and ys:
                if x in date_cols:
                    tmp = df.copy()
                    for yy in ys:
                        tmp[yy] = pd.to_numeric(tmp[yy], errors="coerce")
                    merged = None
                    for yy in ys:
                        ts = eda.timeseries(tmp, x, yy)[[x, yy]]
                        merged = ts if merged is None else merged.merge(ts, on=x, how="outer")
                    table = merged.sort_values(x)
                else:
                    table = df[[x] + ys].sort_values(x)
                fig = charts.line(table, x, ys if len(ys) > 1 else ys[0], dark(),
                                  title=f"{', '.join(ys)} over {x}", height=height)
            elif ctype == "Scatter" and x and y:
                fig = charts.scatter(
                    df, x, y,
                    None if color in (None, "None") else color,
                    None if size in (None, "None") else size,
                    dark=dark(), title=f"{y} vs {x}", height=height, trendline=trend)
                table = df[[x, y]]
            elif ctype == "Pie" and x:
                vc = df[x].value_counts().head(top_n)
                fig = charts.pie(vc, dark(), title=f"Share of {x}")
                fig.update_layout(height=height)
                table = vc.reset_index()
            elif ctype == "Treemap" and x:
                vc = df[x].value_counts().head(top_n)
                fig = charts.treemap(vc, dark(), title=f"{x} breakdown")
                fig.update_layout(height=height)
                table = vc.reset_index()
            elif ctype == "Boxplot" and ys:
                fig = charts.box(df, ys, dark())
                fig.update_layout(height=height)
                table = df[ys].describe().reset_index()
            elif ctype == "Histogram" and x:
                fig = charts.histogram(df, x, dark())
                fig.update_layout(height=height)
                table = df[[x]].describe().reset_index()
            elif ctype == "Heatmap":
                corr = eda.correlation(df)
                if not corr.empty:
                    fig = charts.heatmap(corr, dark())
                    fig.update_layout(height=height)
                    table = corr.reset_index()

            if fig is not None:
                st.plotly_chart(fig, use_container_width=True)

                use_ai = False
                if _ai_ready():
                    use_ai = st.checkbox("✍️ Write a detailed story", value=True)

                # ---- Add this chart (with an auto-written story) to the report ----
                if st.button("➕ Add this chart to the report",
                             use_container_width=True, type="primary"):
                    spec = {"type": ctype, "x": x, "y": y, "ys": ys,
                            "agg": agg_func, "color": color,
                            "title": (fig.layout.title.text or ctype)}
                    # 1) Build the written story (never fails) and add to the queue
                    #    IMMEDIATELY so adding always works and confirms.
                    narrative = summary.narrate_chart(
                        spec, table if table is not None else df, df)
                    if use_ai:
                        facts = narrative.replace("<b>", "").replace("</b>", "")
                        if table is not None:
                            facts += ("\n\nUnderlying data (sample):\n"
                                      + table.head(15).to_csv(index=False))
                        with st.spinner("Writing story, please wait…"):
                            ai_txt = ai_assist.write_chart_story(
                                spec["type"], spec["title"], facts,
                                audience=_ai_audience(df))
                        if ai_txt:
                            narrative = ai_txt
                    item = {"title": spec["title"], "png": None,
                            "aspect": 0.575, "narrative": narrative}
                    st.session_state.report_charts.append(item)
                    # 2) Render the picture with matplotlib (fast, no hang).
                    try:
                        png = chart_image.render(
                            spec, table if table is not None else df, df)
                        item["png"] = png
                        if png:  # true aspect from PNG header -> no distortion
                            import struct
                            w = struct.unpack(">I", png[16:20])[0]
                            h = struct.unpack(">I", png[20:24])[0]
                            item["aspect"] = h / w
                    except Exception:
                        item["png"] = None
                    st.toast(f"✓ Added “{spec['title']}” to the report", icon="✅")
                    st.success(
                        f"✓ Added! There are now {len(st.session_state.report_charts)} "
                        "chart(s) in your report. You can add more, then build the "
                        "PDF from the Export tab.")
                    if item["png"] is None:
                        st.info("Added as a written story. To include the chart "
                                "*picture* too, install matplotlib (pip install "
                                "matplotlib) and restart the app.")

                # ---- Persistent list of everything queued for the report ----
                queue = st.session_state.report_charts
                if queue:
                    with st.container(border=True):
                        st.markdown(f"**📋 In your report: {len(queue)} chart(s)**")
                        for i, item in enumerate(queue):
                            qc1, qc2 = st.columns([6, 1])
                            tag = "" if item.get("png") else "  ·  _story only (no image)_"
                            qc1.markdown(f"{i + 1}. {item['title']}{tag}")
                            if qc2.button("✕", key=f"rm_chart_{i}",
                                          help="Remove from report"):
                                st.session_state.report_charts.pop(i)
                                st.rerun()
                        st.caption("Open the Export tab and click "
                                   "“Build PDF Report” to include these.")

                if show_table and table is not None:
                    st.markdown("##### Underlying data")
                    st.markdown(C.data_table(table), unsafe_allow_html=True)
                    st.download_button("⬇️ Download this chart's data (CSV)",
                                       table.to_csv(index=False).encode(),
                                       "chart_data.csv", "text/csv")
            else:
                st.info("Select the required columns on the left to build your chart.")
        except Exception as e:  # noqa
            log.exception("studio error")
            st.error(f"Could not render chart: {e}")


def _ai_audience(df):
    """Detect (once, cached) the dataset's domain + target audience via AI, so the
    AI tailors reports (e.g. medical data -> written for a physician)."""
    if "ai_audience" in st.session_state:
        return st.session_state["ai_audience"]
    aud = ""
    try:
        facts = ("Columns: " + ", ".join(map(str, list(df.columns)[:25]))
                 + "\nSample rows:\n" + df.head(5).to_csv(index=False))
        aud = ai_assist.detect_dataset_context(facts) or ""
    except Exception:
        aud = ""
    st.session_state["ai_audience"] = aud
    return aud


def _ai_report_context(df, ins):
    """Plain-text factual context (real computed figures) for the AI writer."""
    story = summary.describe_dataset(df, st.session_state.fname)
    cl = lambda s: s.replace("<b>", "").replace("</b>", "")
    return "\n".join([
        "Dataset: " + cl(story["about"]),
        "Composition: " + cl(story["composition"]),
        "Completeness: " + cl(story["completeness"]),
        "Key findings: " + " ".join(ins.get("key_findings", [])),
        "Opportunities: " + " ".join(ins.get("opportunities", [])),
        "Risks: " + " ".join(ins.get("risks", [])),
        "Recommendations: " + " ".join(ins.get("recommendations", [])),
    ])


def insights_view(df):
    st.markdown("## Intelligent Insights")
    ins = _insights(df, (st.session_state.fname or "data") + "::clean")

    if _ai_ready():
        if st.button("✨ Generate detailed AI analysis", type="primary"):
            with st.spinner("Writing a detailed analysis with AI…"):
                txt = ai_assist.write_report_summary(_ai_report_context(df, ins),
                                                     audience=_ai_audience(df))
            st.session_state["ai_summary"] = txt or ""
            if not txt:
                st.warning("AI request didn't go through — showing the built-in "
                           "summary instead. Check your key in AI Assist settings.")

    ai_summary = st.session_state.get("ai_summary")
    summary_text = ai_summary if ai_summary else ins["executive_summary"]
    heading = "🤖 AI Executive Summary" if ai_summary else "📋 Executive Summary"
    st.markdown(
        f"<div class='glass insight-card fade-up'>"
        f"<h4>{heading}</h4>"
        f"<p style='line-height:1.7'>{summary_text}</p></div>",
        unsafe_allow_html=True)
    st.write("")

    sections = [("🔑 Key Findings", "key_findings", "#6C5CE7"),
                ("🚀 Opportunities", "opportunities", "#22C55E"),
                ("⚠️ Risks", "risks", "#EF4444"),
                ("✅ Recommendations", "recommendations", "#00A8CC")]
    for i in range(0, len(sections), 2):
        left, gap, right = st.columns([1, 0.08, 1])
        for col, (title, key, hexc) in zip([left, right], sections[i:i + 2]):
            body = "".join(
                f"<li style='margin:10px 0; line-height:1.6'>{x}</li>"
                for x in ins[key])
            col.markdown(
                f"<div class='glass insight-card fade-up'>"
                f"<h4 style='color:{hexc}'>{title}</h4>"
                f"<ul style='padding-left:20px; margin-top:10px'>{body}</ul></div>",
                unsafe_allow_html=True)
        st.write("")


def export_view(df, rep):
    st.markdown("## Reports & Export")
    cleaned = st.session_state.clean_df if st.session_state.clean_df is not None else df
    ckey = (st.session_state.fname or "data") + "::clean"
    stats = _stats(df, ckey)
    ins = _insights(df, ckey)
    chart_items = st.session_state.get("report_charts", [])

    if chart_items:
        st.info(f"📊 {len(chart_items)} chart(s) from Chart Studio will be included "
                "in the PDF, each with its own written analysis. Add more from the "
                "Charts → Chart Studio screen, or clear them there.")
    if st.session_state.get("report_ml"):
        st.info("🧠 Your Machine Learning result will be included in the PDF — best "
                "model, leaderboard, importance chart, and a written explanation.")

    # ---- Optional: AI-written report summary ----
    use_ai_report = False
    if _ai_ready():
        use_ai_report = st.checkbox(
            "🤖 Use AI to write the report (executive summary + statistics "
            "explanation)", value=True)
        if use_ai_report and not st.session_state.get("ai_summary"):
            st.caption("AI will write the summary when you build the PDF "
                       "(or generate it on the Insights page first).")

    # ---- Let the user choose the file name for every download ----
    import re
    default_name = (st.session_state.fname or "DataInsight").rsplit(".", 1)[0]
    raw_name = st.text_input(
        "📝 File name for your downloads (without extension)",
        value=default_name,
        help="Whatever you type here becomes the file name for the files below. "
             "Tip: to be asked WHERE to save each time, turn on your browser's "
             "“Ask where to save each file before downloading” setting.")
    safe = re.sub(r"[^A-Za-z0-9 _\-]", "", raw_name).strip() or default_name
    st.caption(f"Files will be saved as **{safe}.pdf**, **{safe}.xlsx**, "
               f"**{safe}.csv**, **{safe}.json**.")

    c1, c2, c3, c4 = st.columns(4)
    c1.download_button("⬇️ CSV", df.to_csv(index=False).encode(),
                       f"{safe}.csv", "text/csv", use_container_width=True)
    c2.download_button("⬇️ JSON", df.to_json(orient="records").encode(),
                       f"{safe}.json", "application/json", use_container_width=True)
    with c3:
        if st.button("📄 Build PDF Report", use_container_width=True):
            story = summary.describe_dataset(df, st.session_state.fname)
            ins_pdf = dict(ins)
            ai_stats = st.session_state.get("ai_stats")
            with st.spinner("Building your report, please wait…"):
                aud = _ai_audience(df) if use_ai_report else ""
                if use_ai_report:
                    ai_sum = st.session_state.get("ai_summary")
                    if not ai_sum:
                        ai_sum = ai_assist.write_report_summary(
                            _ai_report_context(df, ins), audience=aud)
                        if ai_sum:
                            st.session_state["ai_summary"] = ai_sum
                    if ai_sum:
                        ins_pdf["executive_summary"] = ai_sum
                    if not ai_stats and not stats.empty:
                        ai_stats = ai_assist.write_stats_explanation(
                            stats.round(3).to_csv(index=False), audience=aud)
                        if ai_stats:
                            st.session_state["ai_stats"] = ai_stats
                # Machine Learning section (optionally rewritten by AI)
                ml_block = st.session_state.get("report_ml")
                if ml_block and use_ai_report:
                    facts = ml_block["narrative"].replace("<b>", "").replace("</b>", "")
                    facts += "\nLeaderboard: " + ", ".join(
                        f"{r['model']} = {r['score']:.3f}"
                        for r in ml_block.get("leaderboard", []))
                    ai_ml = ai_assist.write_ml_analysis(facts, audience=aud)
                    if ai_ml:
                        ml_block = {**ml_block, "narrative": ai_ml}
                pdf = pdf_report.build_pdf(df, rep, stats, ins_pdf, story=story,
                                           chart_items=chart_items, ai_stats=ai_stats,
                                           ml=ml_block)
            st.session_state["_pdf"] = pdf
        if "_pdf" in st.session_state:
            st.download_button("⬇️ Download PDF", st.session_state["_pdf"],
                               f"{safe}.pdf", "application/pdf",
                               use_container_width=True)
    with c4:
        if st.button("📊 Build Excel Report", use_container_width=True):
            xls = excel_report.build_excel(df, cleaned, rep, stats, ins)
            st.session_state["_xls"] = xls
        if "_xls" in st.session_state:
            st.download_button("⬇️ Download Excel", st.session_state["_xls"],
                               f"{safe}.xlsx",
                               "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               use_container_width=True)


def clean_gate(df_raw):
    """Shown until the data is cleaned. Blocks analysis on raw data."""
    st.markdown("## 🔒 Clean your data to unlock this section")
    st.markdown(
        "<div class='glass fade-up' style='padding:24px 28px'>"
        "<p style='font-size:1.05rem; line-height:1.7; margin:0'>"
        "You've seen the <b>original</b> data on the Dashboard — cleaning is the next "
        "step. DataInsight Studio runs its deeper analysis on <b>cleaned</b> data so "
        "every chart, insight and report is accurate. "
        "Run the one-click cleaning to trim stray text, fill missing values, drop "
        "duplicates and cap outliers — then <b>EDA, Charts, Insights and "
        "Reports</b> all unlock, and you can compare the before vs. after.</p></div>",
        unsafe_allow_html=True)
    st.write("")
    c1, c2, c3 = st.columns([1.6, 1, 1])
    if c1.button("🧹 Clean my data now", type="primary", use_container_width=True):
        with st.spinner("Cleaning your dataset…"):
            cleaned, sumry = cleaning.clean(df_raw)
            st.session_state.clean_df = cleaned
            log.info("Cleaned via gate: %s", sumry)
        st.toast("✓ Data cleaned — analysis unlocked!", icon="✅")
        st.rerun()
    c2.metric("Rows", f"{len(df_raw):,}")
    c3.metric("Columns", f"{df_raw.shape[1]}")
    st.caption("Want to review each change first? Open the **Cleaning** page from the "
               "sidebar instead.")


# ──────────────────────── AI Copilot view ─────────────────────────────────

# ── floating AI Copilot widget (bottom-right popup) ─────────────────────────

def inject_copilot_widget(df, rep=None):
    """Floating bottom-right AI chat popup.

    HTML is injected via st.markdown (lives directly in the page — always
    clickable, no iframe interference).  JavaScript is injected via
    components.html (the only way to run JS in Streamlit), accesses the
    elements by ID from the parent document.

    Persistence: conversation history is stored in localStorage so it
    survives Streamlit reruns.  A 30-second AbortController timeout prevents
    the widget freezing when Ollama is slow.
    """
    import json as _j
    import time as _t
    nonce = _t.time_ns()  # unique per rerun → guarantees a fresh widget iframe
    num_cols = df.select_dtypes("number").columns.tolist()
    cat_cols = [c for c in df.columns if c not in num_cols]

    ctx_dict = {
        "fname":   st.session_state.get("fname", "dataset"),
        "rows":    len(df),
        "cols":    df.shape[1],
        "num":     num_cols[:20],
        "cat":     cat_cols[:20],
        "missing": int(df.isna().sum().sum()),
        "dups":    int(df.duplicated().sum()),
        "health":  (rep or {}).get("health", {}).get("score", "?"),
        "cleaned": st.session_state.get("clean_df") is not None,
        "model":   st.session_state.get("ollama_model", "qwen3:8b"),
        "host":    st.session_state.get("ollama_host", "http://localhost:11434"),
    }
    ctx_json = _j.dumps(ctx_dict)

    sys_prompt = _j.dumps(
        "You are DataInsight AI Copilot — a concise data analyst assistant. "
        "Use ONLY the dataset facts provided. Reply in this format:\n"
        "Summary: one sentence.\n"
        "Findings: 2-4 bullet points with real numbers.\n"
        "Tip: one actionable recommendation.\n"
        "Keep answers under 130 words. Be direct and friendly."
    )

    # ── 1. HTML + CSS injected directly into the page (no iframe) ──────────
    st.markdown(f"""
<style>
@keyframes diRing{{ to{{ transform:rotate(360deg); }} }}
@keyframes diPulse{{
  0%,100%{{ box-shadow:0 8px 26px rgba(124,92,252,.45), 0 0 0 0 rgba(99,102,241,.40); }}
  50%{{ box-shadow:0 12px 34px rgba(6,182,212,.55), 0 0 0 12px rgba(99,102,241,0); }}
}}
@keyframes diFloatIn{{ from{{opacity:0;transform:translateY(16px) scale(.96);}} to{{opacity:1;transform:translateY(0) scale(1);}} }}
@keyframes diMsgIn{{ from{{opacity:0;transform:translateY(8px);}} to{{opacity:1;transform:translateY(0);}} }}

#di-fab{{
  position:fixed;bottom:28px;right:28px;z-index:2147483647;
  width:60px;height:60px;border-radius:50%;
  background:linear-gradient(135deg,#7C5CFC 0%,#6366F1 48%,#06B6D4 100%);
  display:flex;align-items:center;justify-content:center;
  cursor:pointer;user-select:none;
  animation:diPulse 3.2s ease-in-out infinite;
  transition:transform .2s ease, filter .2s ease;
}}
#di-fab::before{{        /* rotating conic glow ring */
  content:"";position:absolute;inset:-3px;border-radius:50%;z-index:-1;
  background:conic-gradient(from 0deg,#7C5CFC,#06B6D4,#EC4899,#7C5CFC);
  filter:blur(7px);opacity:.7;animation:diRing 6s linear infinite;
}}
#di-fab svg{{ filter:drop-shadow(0 2px 4px rgba(0,0,0,.28)); }}
#di-fab:hover{{transform:scale(1.12) rotate(6deg);filter:brightness(1.08);}}
#di-panel{{
  position:fixed;bottom:100px;right:28px;z-index:2147483646;
  width:386px;max-width:calc(100vw - 48px);height:542px;
  border-radius:22px;
  background:rgba(255,255,255,.66);
  backdrop-filter:blur(24px) saturate(165%);
  -webkit-backdrop-filter:blur(24px) saturate(165%);
  border:1px solid rgba(255,255,255,.55);
  box-shadow:0 20px 64px rgba(67,56,202,.30), inset 0 1px 0 rgba(255,255,255,.6);
  display:none;flex-direction:column;overflow:hidden;
}}
#di-panel.di-open{{display:flex;animation:diFloatIn .32s cubic-bezier(.2,.8,.2,1);}}
#di-hdr{{
  padding:13px 15px;font-weight:700;font-size:14px;color:#fff;flex-shrink:0;
  background:linear-gradient(120deg,#7C5CFC 0%,#6366F1 50%,#06B6D4 100%);
  display:flex;align-items:center;justify-content:space-between;
  box-shadow:0 2px 18px rgba(99,102,241,.40);
}}
#di-hdr-l{{display:flex;align-items:center;gap:10px;}}
.di-av{{
  width:30px;height:30px;border-radius:50%;flex-shrink:0;
  background:rgba(255,255,255,.22);border:1px solid rgba(255,255,255,.5);
  display:flex;align-items:center;justify-content:center;
}}
#di-sub{{font-size:11px;font-weight:400;opacity:.82;margin-top:1px;}}
#di-hdr-r{{display:flex;align-items:center;gap:6px;}}
.di-hbtn{{
  background:rgba(255,255,255,.20);border:1px solid rgba(255,255,255,.28);color:#fff;
  border-radius:9px;padding:3px 10px;font-size:11px;cursor:pointer;
  white-space:nowrap;transition:background .18s;
}}
.di-hbtn:hover{{background:rgba(255,255,255,.4);}}
#di-msgs{{
  flex:1;overflow-y:auto;padding:14px 13px 6px;
  display:flex;flex-direction:column;gap:10px;
  background:transparent;scroll-behavior:smooth;
}}
.di-m{{
  max-width:91%;padding:10px 14px;border-radius:16px;
  font-size:13.5px;line-height:1.6;white-space:pre-wrap;word-break:break-word;
  animation:diMsgIn .28s ease both;
}}
.di-m.u{{
  align-self:flex-end;
  background:linear-gradient(135deg,#7C5CFC,#06B6D4);
  color:#fff;border-bottom-right-radius:5px;
  box-shadow:0 4px 14px rgba(99,102,241,.32);
}}
.di-m.b{{
  align-self:flex-start;
  background:rgba(255,255,255,.80);color:#1e1e2e;
  border:1px solid rgba(124,92,252,.16);border-bottom-left-radius:5px;
  box-shadow:0 2px 10px rgba(67,56,202,.08);
  backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);
}}
#di-chips{{
  display:flex;flex-wrap:wrap;gap:6px;padding:7px 13px;
  background:transparent;flex-shrink:0;
}}
.di-ch{{
  font-size:12px;padding:5px 11px;border-radius:20px;
  background:rgba(255,255,255,.6);
  border:1.5px solid rgba(124,92,252,.35);color:#6366F1;cursor:pointer;
  transition:all .16s;white-space:nowrap;font-weight:600;
  backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);
}}
.di-ch:hover{{
  background:linear-gradient(135deg,#7C5CFC,#06B6D4);color:#fff;
  border-color:transparent;transform:translateY(-1px);
  box-shadow:0 6px 16px rgba(99,102,241,.32);
}}
#di-stat{{
  font-size:10px;color:#9aa0b5;padding:1px 15px 3px;
  background:transparent;flex-shrink:0;
}}
#di-foot{{
  display:flex;align-items:center;padding:10px 11px;gap:8px;
  border-top:1px solid rgba(124,92,252,.14);
  background:rgba(255,255,255,.5);
  backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);flex-shrink:0;
}}
#di-inp{{
  flex:1;border:1.5px solid rgba(124,92,252,.22);border-radius:13px;
  padding:9px 13px;font-size:13.5px;outline:none;
  background:rgba(255,255,255,.85);
  font-family:inherit;transition:border-color .18s,box-shadow .18s;
}}
#di-inp:focus{{border-color:#7C5CFC;box-shadow:0 0 0 3px rgba(124,92,252,.16);}}
#di-snd{{
  background:linear-gradient(135deg,#7C5CFC,#06B6D4);color:#fff;
  border:none;border-radius:13px;width:40px;height:40px;
  font-size:16px;cursor:pointer;
  display:flex;align-items:center;justify-content:center;flex-shrink:0;
  box-shadow:0 4px 14px rgba(99,102,241,.35);transition:transform .15s,filter .15s;
}}
#di-snd:hover{{transform:translateY(-1px);filter:brightness(1.08);}}
#di-snd:disabled{{opacity:.4;cursor:not-allowed;}}
</style>

<div id="di-fab" title="AI Copilot">
  <svg viewBox="0 0 24 24" width="29" height="29" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M12 2.4l2.0 6.2 6.2 2.0-6.2 2.0L12 18.8l-2.0-6.2L3.8 10.6l6.2-2.0L12 2.4z" fill="#ffffff"/>
    <circle cx="19.0" cy="5.0" r="1.55" fill="#ffffff" opacity=".95"/>
    <circle cx="5.3" cy="16.8" r="1.05" fill="#ffffff" opacity=".85"/>
  </svg>
</div>

<div id="di-panel">
  <div id="di-hdr">
    <div id="di-hdr-l">
      <span class="di-av">
        <svg viewBox="0 0 24 24" width="17" height="17" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 2.4l2.0 6.2 6.2 2.0-6.2 2.0L12 18.8l-2.0-6.2L3.8 10.6l6.2-2.0L12 2.4z" fill="#ffffff"/>
          <circle cx="19.0" cy="5.0" r="1.4" fill="#ffffff" opacity=".95"/>
        </svg>
      </span>
      <div>
        <div>DataInsight AI Copilot</div>
        <div id="di-sub">Ask anything about your data</div>
      </div>
    </div>
    <div id="di-hdr-r">
      <button class="di-hbtn" id="di-clr">Clear</button>
      <button class="di-hbtn" id="di-x" style="font-size:18px;padding:2px 8px">&#215;</button>
    </div>
  </div>
  <div id="di-msgs"></div>
  <div id="di-chips"></div>
  <div id="di-stat"></div>
  <div id="di-foot">
    <input id="di-inp" placeholder="Ask about your data&#8230;" autocomplete="off"/>
    <button id="di-snd">&#10148;</button>
  </div>
</div>
""", unsafe_allow_html=True)

    # ── 2. JavaScript only — runs in iframe, reads elements from parent ─────
    js = f"""
<script>
// build nonce {nonce}  (forces Streamlit to reload this iframe every rerun)
(function init(){{
  // Access elements injected by st.markdown into the parent page
  var doc = window.parent ? window.parent.document : document;
  var fab   = doc.getElementById('di-fab');
  var panel = doc.getElementById('di-panel');
  var msgs  = doc.getElementById('di-msgs');
  var inp   = doc.getElementById('di-inp');
  var snd   = doc.getElementById('di-snd');
  var chips = doc.getElementById('di-chips');
  var stat  = doc.getElementById('di-stat');

  // The button HTML (injected by st.markdown) may not be painted yet when this
  // iframe script first runs. Instead of giving up (which left the click dead
  // forever on first load), retry until the elements exist.
  if (!fab || !panel) {{ setTimeout(init, 60); return; }}

  // Update context on every rerun (idempotent)
  window.parent._DIC = {ctx_json};

  // NOTE: do NOT early-return on reruns. Streamlit destroys and recreates this
  // component iframe on every rerun, which kills the closure that owns the FAB
  // click handler. We must re-bind handlers each run. Using `.onclick =` (not
  // addEventListener) makes re-binding idempotent — it overwrites, never stacks.

  var C = window.parent._DIC;
  var SYS = {sys_prompt};
  var HIST_KEY = 'di_hist_v3';
  var busy = false;

  // ── Restore history from localStorage ──────────────────────────────────
  var hist = [];
  try {{ var s = localStorage.getItem(HIST_KEY); if(s) hist = JSON.parse(s); }} catch(e){{}}
  function saveHist(){{ try{{ localStorage.setItem(HIST_KEY, JSON.stringify(hist.slice(-30))); }}catch(e){{}} }}

  function renderMsg(txt, cls){{
    var d = doc.createElement('div');
    d.className = 'di-m ' + cls;
    d.textContent = txt;
    msgs.appendChild(d);
    msgs.scrollTop = msgs.scrollHeight;
    return d;
  }}
  // Render saved history. Clear first so re-binding on a rerun doesn't
  // duplicate messages (msgs lives in the parent DOM and persists across reruns).
  msgs.innerHTML = '';
  hist.forEach(function(m){{ renderMsg(m.content, m.role==='user'?'u':'b'); }});

  // ── Context string ──────────────────────────────────────────────────────
  function cx(){{
    var c = window.parent._DIC || C;
    return 'Dataset: '+c.fname+' | Rows: '+c.rows+' | Cols: '+c.cols
      +'\\nNumeric: '+c.num.join(', ')
      +'\\nCategorical: '+c.cat.join(', ')
      +'\\nMissing: '+c.missing+' | Dups: '+c.dups
      +'\\nHealth: '+c.health+'/100 | Cleaned: '+(c.cleaned?'Yes':'No');
  }}

  // ── Follow-up chips ─────────────────────────────────────────────────────
  // A diverse pool of starter questions, each routing to a DIFFERENT answer.
  // We always show a random mix so the suggestions never loop back to the same
  // response (the old version derived chips from the answer text, which made
  // e.g. a "missing values" answer suggest more "missing" chips forever).
  var STARTERS = [
    'Describe my dataset','How many duplicate rows?','Any outliers?',
    'Show correlations','What columns are there?','Key statistics',
    'Data quality score','Can I predict outcomes with ML?',
    'Can I forecast trends?','How do I export a report?',
    'How many missing values?','What can you do?'
  ];
  function pickChips(exclude){{
    var pool=STARTERS.filter(function(s){{ return s!==exclude; }});
    for(var i=pool.length-1;i>0;i--){{
      var j=Math.floor(Math.random()*(i+1)), t=pool[i]; pool[i]=pool[j]; pool[j]=t;
    }}
    return pool.slice(0,4);
  }}
  // Kept for compatibility with existing call sites; ignores the response text
  // and just returns a fresh, varied set every time.
  function followUps(resp){{ return pickChips(null); }}
  function showChips(qs){{
    chips.innerHTML='';
    qs.forEach(function(q){{
      var b=doc.createElement('button'); b.className='di-ch'; b.textContent=q;
      b.onclick=function(){{ inp.value=q; go(); }};
      chips.appendChild(b);
    }});
  }}

  // ── Offline fallback ────────────────────────────────────────────────────
  function fallback(m){{
    var c=window.parent._DIC||C;
    var q=m.toLowerCase();
    var numList=c.num.slice(0,6).join(', ')||'none';
    var catList=c.cat.slice(0,6).join(', ')||'none';
    var missPct=c.rows>0?Math.round(c.missing/(c.rows*c.cols)*100):0;
    var dupPct=c.rows>0?Math.round(c.dups/c.rows*100):0;
    var cleanTxt=c.cleaned?'Yes ✓':'No — go to Cleaning first';

    if(/overview|describe|summar|about|tell me|what is this|introduction/.test(q))
      return 'Summary: '+c.fname+' has '+c.rows.toLocaleString()+' rows and '+c.cols+' columns.\\nFindings:\\n• '+c.num.length+' numeric: '+numList+'\\n• '+c.cat.length+' categorical: '+catList+'\\n• '+c.missing+' missing cells ('+missPct+'% of all cells)\\n• '+c.dups+' duplicate rows ('+dupPct+'%)\\n• Health: '+c.health+'/100 | Cleaned: '+cleanTxt+'\\nTip: Start with Cleaning, then explore EDA and Charts.';
    if(/missing|null|empty|\bna\b|\bnan\b/.test(q))
      return 'Summary: '+c.missing+' missing cells found in '+c.fname+'.\\nFindings:\\n• '+missPct+'% of all cells are missing\\n• Numeric gaps → fill with median (robust to outliers)\\n• Text gaps → fill with most common value or "Unknown"\\n• Missing data skews statistics and hurts ML accuracy\\nTip: Go to Cleaning → set "Missing numbers → median" and "Missing text → most common" → click Apply.';
    if(/duplicate|repeated row|identical/.test(q))
      return 'Summary: '+c.dups+' duplicate rows detected ('+dupPct+'% of data).\\nFindings:\\n• '+c.dups+' rows are exact copies of another row\\n• Duplicates inflate counts, skew averages, mislead ML\\n• '+( c.rows - c.dups)+' unique rows after removal\\nTip: Go to Cleaning → enable "Drop duplicate rows" → Apply & prepare data.';
    if(/outlier|extreme value|anomal/.test(q))
      return 'Summary: Outliers are values unusually far from the rest.\\nFindings:\\n• Detected via IQR: values beyond Q1−1.5×IQR or Q3+1.5×IQR\\n• Most likely in: '+numList+'\\n• Outliers distort means, correlations, and ML predictions\\n• "Cap" keeps them in range instead of deleting rows\\nTip: Go to Cleaning → enable "Cap extreme outliers (IQR)" → Apply. Use Charts → Boxplot to visualise.';
    if(/\bcolumn|\bfeature|\bfield|\bvariable|what.*contain|list.*col/.test(q))
      return 'Summary: '+c.fname+' has '+c.cols+' columns — '+c.num.length+' numeric and '+c.cat.length+' categorical.\\nFindings:\\n• Numeric ('+c.num.length+'): '+numList+(c.num.length>6?'…':'')+'\\n• Categorical ('+c.cat.length+'): '+catList+(c.cat.length>6?'…':'')+'\\n• Numeric: support stats, ML, histograms, scatter\\n• Categorical: support bar charts, grouping, pie charts\\nTip: Go to EDA for full column breakdown.';
    if(/statistic|mean\b|median\b|average|std|standard dev|\bmin\b|\bmax\b|describe|variance/.test(q))
      return 'Summary: Key statistics for '+c.num.length+' numeric columns in '+c.fname+'.\\nFindings:\\n• Numeric columns: '+numList+'\\n• Mean = average; Median = middle value (more robust to outliers)\\n• If mean >> median: right-skewed data (a few very high values)\\n• Std Dev = how spread out values are\\nTip: Go to EDA → Statistical Summary for mean, std, min, max, quartiles per column.';
    if(/health|quality score|data quality|how clean/.test(q))
      return 'Summary: '+c.fname+' health score is '+c.health+'/100.\\nFindings:\\n• Missing cells: '+c.missing+' ('+missPct+'%)\\n• Duplicate rows: '+c.dups+' ('+dupPct+'%)\\n• Above 85 = excellent | 70–84 = good | below 70 = needs work\\n• Cleaned: '+cleanTxt+'\\nTip: Go to Cleaning, apply fixes, re-check the gauge on Dashboard.';
    if(/correlat|heatmap|relationship between|how.*relate/.test(q))
      return 'Summary: Correlation measures how strongly two columns move together.\\nFindings:\\n• Range: −1 (perfect inverse) to +1 (perfect positive)\\n• Near 0 = no linear relationship\\n• High feature↔target correlation = strong ML signal\\n• High feature↔feature correlation = multicollinearity risk\\n• Applies to: '+numList+'\\nTip: Go to EDA → Correlation Analysis, or Charts → Heatmap.';
    if(/histogram|distribut|how.*spread/.test(q))
      return 'Summary: A histogram shows how values are spread across a column.\\nFindings:\\n• Best for numeric columns: '+numList+'\\n• Bell shape = roughly normal distribution\\n• Skewed right = most values low, a few very high\\n• Multiple peaks may indicate sub-groups in data\\nTip: Go to Charts → Histogram and pick a column, or EDA → Distribution Analysis.';
    if(/scatter|plot.*vs|\bversus\b/.test(q))
      return 'Summary: A scatter plot shows the relationship between two numeric columns.\\nFindings:\\n• Points in a line = strong correlation\\n• Random scatter = no relationship\\n• Isolated points = outliers\\n• Best pair to start: '+(c.num.length>=2?c.num[0]+' vs '+c.num[1]:'pick any two numeric columns')+'\\nTip: Go to Charts → Scatter, pick X and Y columns.';
    if(/\bclean|\bfix|\brepair|\bprepare|what.*wrong|issues/.test(q))
      return 'Summary: '+c.fname+' has '+(c.missing+c.dups)+' total issues to fix.\\nFindings:\\n• '+c.missing+' missing cells → fill numeric with median, text with most common\\n• '+c.dups+' duplicate rows → safe to drop\\n• Cap outliers to protect model accuracy\\n• Cleaned: '+cleanTxt+'\\nTip: Go to Cleaning, keep defaults, click "Apply & prepare data" — fixes everything in one click.';
    if(/\bml\b|machine learn|predict|classif|regression|model|accuracy|train/.test(q))
      return 'Summary: '+c.num.length+' numeric columns are available for machine learning.\\nFindings:\\n• Features: '+numList+'\\n• Auto-ML tests multiple models and picks the best automatically\\n• Classification = predict a category | Regression = predict a number\\n• Cleaned data produces significantly better models\\nTip: Go to Machine Learning → select target column → click "Find the best model".';
    if(/forecast|future|time series|trend over/.test(q))
      return 'Summary: Forecasting projects a numeric measure forward from past trends.\\nFindings:\\n• Requires a date/time column and a numeric measure\\n• Supports daily, weekly, monthly, quarterly, yearly periods\\n• Shaded band = uncertainty range (widens further out)\\n• Back-test accuracy = how well it predicted recent known history\\nTip: Go to Forecast, pick date column and measure, set periods ahead.';
    if(/skew|normal dist|kurtosis/.test(q))
      return 'Summary: Skewness measures how lopsided a column\\'s distribution is.\\nFindings:\\n• Skewness = 0: symmetric (normal-like)\\n• Positive (>0): tail pulls right — most values low, a few very high\\n• Negative (<0): tail pulls left — most values high, a few very low\\n• High skew can hurt ML; log-transform often helps\\nTip: Go to EDA → Statistical Summary to see skewness per column.';
    if(/export|report|pdf|download|excel/.test(q))
      return 'Summary: DataInsight Studio exports as PDF or Excel.\\nFindings:\\n• PDF: data quality, statistics, insights, and any charts you added\\n• Excel: structured workbook with raw, cleaned data, and stats\\n• Add charts from Chart Studio before building the PDF\\n• Ollama writes the executive summary automatically if connected\\nTip: Go to Export → optionally add charts → "Build PDF Report".';
    if(/what can you|how.*work|help|capabilities/.test(q))
      return 'Summary: I can answer any question about '+c.fname+'.\\nFindings:\\n• Data quality: missing values, duplicates, outliers, health score\\n• Statistics: mean, median, std, skewness, correlations\\n• Charts: which type and which columns to use\\n• Cleaning: what to fix and exact steps\\n• Machine learning: models, accuracy, feature importance\\nTip: Try "What are the main issues?" or "Which columns are best for ML?"';
    return 'Summary: Analysing '+c.fname+' — '+c.rows.toLocaleString()+' rows, '+c.cols+' columns.\\nFindings:\\n• Numeric ('+c.num.length+'): '+numList+'\\n• Categorical ('+c.cat.length+'): '+catList+'\\n• Missing: '+c.missing+' | Duplicates: '+c.dups+' | Health: '+c.health+'/100\\n• Cleaned: '+cleanTxt+'\\nTip: Ask about missing values, statistics, charts, cleaning, or machine learning.';
  }}

  // ── Main send ───────────────────────────────────────────────────────────
  async function go(){{
    if(busy) return;
    var txt=(inp.value||'').trim(); if(!txt) return;
    inp.value=''; busy=true; snd.disabled=true; chips.innerHTML='';
    renderMsg(txt,'u');
    hist.push({{role:'user',content:txt}}); saveHist();
    var ty=renderMsg('…','b');
    var c=window.parent._DIC||C;
    var ms=[{{role:'system',content:SYS+'\\n\\n'+cx()}}].concat(hist.slice(-12));
    var ctrl=new AbortController();
    var timer=setTimeout(function(){{ctrl.abort();}},30000);
    try{{
      var resp=await fetch(c.host+'/api/chat',{{
        method:'POST',
        headers:{{'Content-Type':'application/json'}},
        signal:ctrl.signal,
        body:JSON.stringify({{model:c.model,messages:ms,stream:true,think:false,
          options:{{temperature:0.35,num_predict:320}}}})
      }});
      clearTimeout(timer);
      if(!resp.ok) throw new Error('HTTP '+resp.status);
      var reader=resp.body.getReader(), decoder=new TextDecoder(), full='';
      ty.textContent='';
      while(true){{
        var chunk=await reader.read(); if(chunk.done) break;
        var lines=decoder.decode(chunk.value).split('\\n');
        for(var i=0;i<lines.length;i++){{
          var l=lines[i].trim(); if(!l) continue;
          try{{
            var obj=JSON.parse(l);
            if(obj.message&&obj.message.content){{
              full+=obj.message.content;
              var shown=full.replace(/<think>[\\s\\S]*?<\\/think>/g,'')
                            .replace(/<think>[\\s\\S]*$/,'').trim();
              ty.textContent=shown||'…';
              msgs.scrollTop=msgs.scrollHeight;
            }}
          }}catch(e){{}}
        }}
      }}
      var clean=full.replace(/<think>[\\s\\S]*?<\\/think>/g,'').trim()||full;
      ty.textContent=clean;
      hist.push({{role:'assistant',content:clean}}); saveHist();
      stat.textContent='Powered by '+c.model+' (local Ollama)';
      showChips(followUps(clean));
    }}catch(e){{
      clearTimeout(timer);
      var fb=fallback(txt);
      ty.textContent=fb;
      hist.push({{role:'assistant',content:fb}}); saveHist();
      stat.textContent=e.name==='AbortError'?'Ollama timed out — showing offline answer':'Offline mode — install Ollama for full AI';
      showChips(followUps(fb));
    }}
    busy=false; snd.disabled=false; inp.focus();
  }}

  // ── Events ──────────────────────────────────────────────────────────────
  fab.onclick=function(){{
    panel.classList.toggle('di-open');
    if(panel.classList.contains('di-open')){{
      msgs.scrollTop=msgs.scrollHeight;
      setTimeout(function(){{inp.focus();}},200);
      if(hist.length===0)
        showChips(pickChips(null));
    }}
  }};
  doc.getElementById('di-x').onclick=function(){{ panel.classList.remove('di-open'); }};
  doc.getElementById('di-clr').onclick=function(){{
    hist=[]; msgs.innerHTML=''; chips.innerHTML=''; stat.textContent='';
    try{{localStorage.removeItem(HIST_KEY);}}catch(e){{}}
    showChips(pickChips(null));
  }};
  snd.onclick=go;
  inp.onkeydown=function(e){{if(e.key==='Enter'&&!e.shiftKey){{e.preventDefault();go();}} }};

  if(hist.length>0) msgs.scrollTop=msgs.scrollHeight;
  else showChips(pickChips(null));
}})();
</script>
"""
    components.html(js, height=0, scrolling=False)



def copilot_page_view(df: "pd.DataFrame", rep: dict | None = None,
                      df_raw: "pd.DataFrame | None" = None):
    """Full-page AI Copilot chat — rebuilt with native Streamlit chat components."""

    st.markdown("""
<style>
@keyframes cpSpin{ to{ transform:rotate(360deg); } }
@keyframes cpFloat{ 0%,100%{ transform:translateY(0); } 50%{ transform:translateY(-6px); } }
.cp-hero{
  position:relative; overflow:hidden;
  display:flex; align-items:center; gap:18px;
  padding:24px 28px; margin:2px 0 10px; border-radius:22px;
  background:linear-gradient(120deg, rgba(124,92,252,.18), rgba(99,102,241,.10) 45%, rgba(6,182,212,.16));
  border:1px solid rgba(124,92,252,.22);
  backdrop-filter:blur(16px) saturate(150%); -webkit-backdrop-filter:blur(16px) saturate(150%);
  box-shadow:0 16px 48px rgba(67,56,202,.16), inset 0 1px 0 rgba(255,255,255,.55);
  animation:fadeUp .5s cubic-bezier(.2,.8,.2,1) both;
}
.cp-hero::after{ content:""; position:absolute; width:260px; height:260px; border-radius:50%;
  right:-70px; top:-100px; pointer-events:none;
  background:radial-gradient(circle, rgba(6,182,212,.32), transparent 70%); filter:blur(6px); }
.cp-orb{
  position:relative; flex-shrink:0; width:64px; height:64px; border-radius:50%;
  background:linear-gradient(135deg,#7C5CFC 0%,#6366F1 50%,#06B6D4 100%);
  display:flex; align-items:center; justify-content:center;
  box-shadow:0 10px 28px rgba(99,102,241,.45);
  animation:cpFloat 5s ease-in-out infinite;
}
.cp-orb::before{ content:""; position:absolute; inset:-3px; border-radius:50%; z-index:-1;
  background:conic-gradient(from 0deg,#7C5CFC,#06B6D4,#EC4899,#7C5CFC);
  filter:blur(9px); opacity:.7; animation:cpSpin 6s linear infinite; }
.cp-orb svg{ filter:drop-shadow(0 2px 5px rgba(0,0,0,.28)); }
.cp-badge{ display:inline-block; margin-bottom:7px; padding:3px 11px; border-radius:999px;
  font-size:.64rem; letter-spacing:1.6px; text-transform:uppercase; font-weight:700;
  color:#6366F1; background:rgba(99,102,241,.12); border:1px solid rgba(99,102,241,.32); }
.cp-ttl{ font-family:'Sora',sans-serif; font-weight:800; font-size:2rem; line-height:1.04; margin:0;
  background:linear-gradient(120deg,#16162B 0%,#6366F1 55%,#06B6D4 100%);
  -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent; }
.cp-sub{ margin:7px 0 0; color:#5B6170; font-size:.96rem; line-height:1.5; max-width:640px; }
/* frosted-glass chat bubbles */
[data-testid="stChatMessage"]{
  background:rgba(255,255,255,.62);
  backdrop-filter:blur(8px); -webkit-backdrop-filter:blur(8px);
  border:1px solid rgba(124,92,252,.14); border-radius:16px;
  box-shadow:0 4px 18px rgba(67,56,202,.07);
}
[data-testid="stChatInput"]{
  border-radius:14px; border:1px solid rgba(124,92,252,.22) !important;
  box-shadow:0 6px 20px rgba(67,56,202,.08);
}
[data-testid="stChatInput"]:focus-within{
  border-color:#7C5CFC !important; box-shadow:0 0 0 3px rgba(124,92,252,.16);
}
</style>
<div class="cp-hero">
  <div class="cp-orb">
    <svg viewBox="0 0 24 24" width="33" height="33" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path d="M12 2.4l2.0 6.2 6.2 2.0-6.2 2.0L12 18.8l-2.0-6.2L3.8 10.6l6.2-2.0L12 2.4z" fill="#ffffff"/>
      <circle cx="19.0" cy="5.0" r="1.6" fill="#ffffff" opacity=".95"/>
      <circle cx="5.3" cy="16.8" r="1.1" fill="#ffffff" opacity=".85"/>
    </svg>
  </div>
  <div>
    <span class="cp-badge">Local &middot; Private AI</span>
    <div class="cp-ttl">AI Copilot</div>
    <p class="cp-sub">Ask anything about your data — cleaning advice, statistics, charts,
    machine learning, or any concept you want explained.</p>
  </div>
</div>
""", unsafe_allow_html=True)

    # ── Session state init ──────────────────────────────────────────────────
    if "copilot_history" not in st.session_state:
        st.session_state.copilot_history = []

    # ── Dataset context ─────────────────────────────────────────────────────
    fname = st.session_state.get("fname", "dataset")
    clean_df = st.session_state.get("clean_df")
    automl_result = st.session_state.get("automl_result")

    context = copilot.build_context(
        df=df,
        df_raw=df_raw,
        rep=rep,
        fname=fname,
        clean_df=clean_df,
        automl_result=automl_result,
    )

    # ── AI status banner ────────────────────────────────────────────────────
    ollama_up = _ai_ready()
    model = st.session_state.get("ollama_model", "qwen3:8b")
    host = st.session_state.get("ollama_host", "http://localhost:11434")

    status_col, clear_col = st.columns([5, 1])
    with status_col:
        if ollama_up:
            st.success(f"🟢 AI online — model: **{model}**")
        else:
            st.info(
                "⚪ Ollama not detected — running in **smart offline mode**. "
                "Install Ollama from [ollama.com](https://ollama.com) and pull a model "
                "(`ollama pull qwen3:8b`) to unlock full AI responses."
            )
    with clear_col:
        if st.session_state.copilot_history:
            if st.button("🗑️ Clear", use_container_width=True,
                         help="Clear conversation history"):
                st.session_state.copilot_history = []
                st.rerun()

    st.divider()

    # ── Suggested prompts (only shown when conversation is empty) ───────────
    if not st.session_state.copilot_history:
        st.markdown("**💡 Try one of these to get started:**")
        suggestions = [
            ("🔍 Data overview",        "Give me an overview of my dataset"),
            ("❓ Missing values",        "What are the missing values in my data?"),
            ("📊 Column info",           "What columns does my dataset have?"),
            ("📈 Statistics",            "Describe the key statistics for my data"),
            ("🧹 Cleaning advice",       "What should I clean first in my data?"),
            ("🤖 ML readiness",          "Which columns are best for machine learning?"),
            ("🔗 Correlations",          "Which columns are most correlated?"),
            ("⚠️ Outliers",             "Are there any outliers in my dataset?"),
        ]
        c1, c2 = st.columns(2)
        for i, (label, prompt) in enumerate(suggestions):
            col = c1 if i % 2 == 0 else c2
            if col.button(label, key=f"cop_sugg_{i}", use_container_width=True):
                st.session_state.copilot_history.append(
                    {"role": "user", "content": prompt}
                )
                st.rerun()
        st.divider()

    # ── Render existing conversation ────────────────────────────────────────
    for msg in st.session_state.copilot_history:
        avatar = "✦" if msg["role"] == "assistant" else None
        with st.chat_message(msg["role"], avatar=avatar):
            st.markdown(msg["content"])

    # ── Chat input ──────────────────────────────────────────────────────────
    user_input = st.chat_input("Ask about your data…")

    if user_input:
        with st.chat_message("user"):
            st.markdown(user_input)
        st.session_state.copilot_history.append(
            {"role": "user", "content": user_input}
        )

        with st.chat_message("assistant", avatar="✦"):
            with st.spinner("Thinking…"):
                history_so_far = st.session_state.copilot_history[:-1]
                if ollama_up:
                    response = copilot.chat(
                        user_message=user_input,
                        history=history_so_far,
                        context=context,
                        model=model,
                        host=host,
                        max_tokens=900,
                    )
                    if not response:
                        response = copilot.rule_based_response(
                            user_input, df, rep, clean_df, automl_result
                        )
                else:
                    response = copilot.rule_based_response(
                        user_input, df, rep, clean_df, automl_result
                    )
            st.markdown(response)

        st.session_state.copilot_history.append(
            {"role": "assistant", "content": response}
        )

    with st.expander("📋 Dataset context sent to AI", expanded=False):
        st.code(context, language="text")


def main():
    init_state()
    st.markdown(theme.css(st.session_state.theme), unsafe_allow_html=True)
    components.html(effects.fx_html(), height=0)

    with st.sidebar:
        st.markdown(
            "<div class='brand'>"
            "<div class='brand-logo'>\U0001f4ca</div>"
            "<div class='brand-txt'>"
            "<div class='brand-title'>DataInsight</div>"
            "<div class='brand-sub'>STUDIO</div>"
            "</div></div>",
            unsafe_allow_html=True)
        st.divider()
        if st.session_state.df is not None:
            _nav_icons = {"Dashboard": "\U0001f4ca", "Cleaning": "\U0001f9f9",
                          "EDA": "\U0001f52c",
                          "Charts": "\U0001f4c8", "Pivot": "\U0001f9ee",
                          "Forecast": "\U0001f52e",
                          "Machine Learning": "\U0001f9e0", "Insights": "\U0001f4a1",
                          "Export": "\U0001f4e4"}
            _nav_labels = {"EDA": "Exploratory Data Analysis"}
            page = st.radio(
                "Navigate", ["Dashboard", "Cleaning", "EDA", "Charts",
                             "Pivot", "Forecast", "Machine Learning",
                             "Insights", "Export"],
                label_visibility="collapsed",
                format_func=lambda p: f"{_nav_icons.get(p, chr(8226))}   {_nav_labels.get(p, p)}")
            st.divider()
            df0 = st.session_state.df
            st.markdown("#### Dataset")
            st.caption(f"\U0001f4c1 {st.session_state.fname}")
            st.markdown(
                f"<div style='font-size:0.9rem; line-height:1.6'>"
                f"<b>{len(df0):,}</b> rows &nbsp;·&nbsp; "
                f"<b>{df0.shape[1]}</b> columns</div>",
                unsafe_allow_html=True)
            if st.button("\U0001f504 Load new dataset", use_container_width=True):
                st.session_state.df = None
                for k in ("_pdf", "_xls", "clean_df", "report_charts",
                          "ai_summary", "ai_stats", "automl_result", "report_ml",
                          "ai_audience", "ml_ai_analysis",
                          "_raw_bytes", "_abbrev_suggestions", "_confirmed_renames",
                          "_encoded_suggestions", "_confirmed_decode",
                          "copilot_history", "copilot_pending"):
                    st.session_state.pop(k, None)
                st.rerun()
        else:
            page = "Landing"
            st.markdown("#### \U0001f680 How it works")
            st.markdown(
                "1. **Upload** a CSV or Excel file\n"
                "2. **Review** quality issues on the Dashboard\n"
                "3. **Clean** your data in one click\n"
                "4. **Explore** charts and insights\n"
                "5. **Export** a polished PDF or Excel report")
            st.divider()
            st.markdown("#### \U0001f4c2 Supported formats")
            st.caption("CSV  ·  XLSX  ·  XLS  — up to 500 MB")
            st.divider()
            st.markdown("#### \U0001f4a1 Tip")
            st.info("No data handy? Try a sample file with deliberate errors "
                    "to see every feature in action.")
            st.caption("100% offline · No internet required · Your data never leaves your PC")

        st.divider()
        with st.expander("\U0001f916 AI Assist (optional)"):
            st.caption("Runs a free, local AI on your own computer (via Ollama) for "
                       "detailed reports, chart storytelling and forecast analysis. "
                       "No key, no internet, your data never leaves your PC. Without "
                       "it, the app uses its built-in offline writing.")
            st.session_state["ollama_model"] = st.selectbox(
                "Local model",
                ["qwen3:8b", "llama3.1:8b", "deepseek-r1:8b", "gemma3:4b",
                 "llama3.2:3b", "qwen2.5:3b", "gemma3:1b", "mistral"],
                index=0,
                help="Default: qwen3:8b — best quality, needs ~6 GB+ VRAM "
                     "(otherwise it overflows to CPU and feels slow). "
                     "Download first, e.g.  ollama pull qwen3:8b. "
                     "On a small 4 GB GPU pick a 3B/4B model like "
                     "llama3.2:3b or gemma3:4b for speed.")
            st.session_state["ollama_host"] = st.text_input(
                "Ollama address (advanced)",
                value=st.session_state.get("ollama_host", "http://localhost:11434"))
            if st.button("Test connection", use_container_width=True):
                ok, msg = ai_assist.test_connection()
                (st.success if ok else st.error)(msg)
            if _ai_ready():
                st.caption("\U0001f7e2 Local AI detected — AI features are available.")
            else:
                st.caption("⚪ Ollama not detected — using offline writing. "
                           "Install it from ollama.com to enable AI.")

        with st.expander("⚙️ System / GPU"):
            g = ml.gpu_status()
            if not g["torch"]:
                st.caption("PyTorch isn't installed. For GPU-powered ML features "
                           "later, install it — see **requirements-ml.txt**.")
            elif g["cuda"]:
                vram = (f" · {g['vram_free_gb']:.1f}/{g['vram_total_gb']:.1f} GB free"
                        if g["vram_total_gb"] else "")
                st.caption(f"\U0001f7e2 PyTorch **{g['torch_version']}** on GPU — "
                           f"{g['name']}{vram}")
            else:
                st.caption(f"\U0001f7e1 PyTorch **{g['torch_version']}** on **CPU** "
                           "(no CUDA GPU detected). Install the CUDA build of torch.")

    if st.session_state.df is None:
        landing()
        return

    df_raw = st.session_state.df

    if page != "Charts":
        st.session_state.studio = False

    cleaned_ready = st.session_state.clean_df is not None

    if not cleaned_ready and page not in ("Dashboard", "Cleaning"):
        clean_gate(df_raw)
        return

    if cleaned_ready:
        df = st.session_state.clean_df
        key = (st.session_state.fname or "data") + "::clean"
    else:
        df = df_raw
        key = (st.session_state.fname or "data") + "::raw"
    rep = _report(df, key)
    inject_copilot_widget(df, rep)

    if page == "Dashboard":
        dashboard(df, rep)
    elif page == "Cleaning":
        cleaning_view(df_raw)
    elif page == "EDA":
        eda_view(df)
    elif page == "Charts":
        chart_studio(df)
    elif page == "Pivot":
        pivot_view(df)
    elif page == "Forecast":
        forecast_view(df)
    elif page == "Machine Learning":
        ml_view(df)
    elif page == "Insights":
        insights_view(df)
    elif page == "Export":
        export_view(df, rep)


if __name__ == "__main__":
    main()
