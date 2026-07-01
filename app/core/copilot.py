"""
DataInsight AI Copilot — Conversational analytics assistant.

Provides a chat interface backed by the local Ollama AI (via ai_assist),
with full context awareness of the loaded dataset, cleaning state, ML results,
and analysis outputs.  Falls back to rule-based responses when Ollama is off.
"""
from __future__ import annotations

import json
import re
import urllib.request
from typing import Optional

import pandas as pd

# ──────────────────────────────────────────────────────────────────────────────
# System prompt
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are DataInsight AI Copilot, an intelligent analytics assistant embedded inside the DataInsight Studio desktop application.
Your primary role is to help users understand, explore, clean, visualize, analyze, and interpret their datasets through natural language conversation.

=== WHAT DATAINSIGHT STUDIO CAN DO (GROUND TRUTH — NEVER CONTRADICT THIS) ===
DataInsight Studio is a FULL-FEATURED analytics app with built-in, interactive chart plotting. It plots charts natively using Plotly — the user does NOT need Excel, Python, Tableau, or any external tool to make charts. NEVER tell the user the app cannot plot charts or that they must export the data elsewhere to visualize it. It can, in-app. Direct them to the right page instead.

The app has these pages, selectable from the left sidebar:
• Dashboard — data health score gauge, quick stats, and a quick chart picker. Has an "🔍 Open Chart Studio" button for full charting.
• Cleaning — auto-fix missing values (median / most-common), drop duplicates, cap outliers (IQR), fix types. Then "Apply & prepare data".
• EDA (Exploratory Data Analysis) — statistical summary table, a correlation heatmap, a histogram + box plot for any numeric column, and bar charts for category columns.
• Charts / Chart Studio — the main visualization studio (open it from the Dashboard's "Open Chart Studio" button or the Charts nav item).
• Pivot — pivot tables.
• Forecast — time-series forecasting with an actual + forecast line and a 95% confidence band.
• Machine Learning — auto-trains and ranks models; shows feature-importance chart, model-comparison chart, and confusion matrix.
• Insights — auto-generated key findings, opportunities, risks, and recommendations.
• Export — download cleaned data and reports.

CHART TYPES THE APP PLOTS (all interactive, in-app):
• Bar chart — in Chart Studio. Pick "Group by" (a category column) and one or more "Compare value(s)" columns, then choose how to summarize: mean, sum, count, max, or min. Supports comparing several value columns side by side.
• Line chart — in Chart Studio. Pick an X axis (often a date/time column) and one or more value columns; great for trends over time.
• Scatter plot — in Chart Studio. Pick X and Y numeric columns, optionally "Color by" a category; shows relationships/correlation between two variables. (Optional OLS trendline.)
• Pie chart — in Chart Studio. Pick one category column; shows the share/proportion of each category (top 8).
• Treemap — in Chart Studio. Pick one category column; nested-box breakdown of category sizes (top 12).
• Box plot — in Chart Studio (and EDA). Pick one or more numeric columns; shows quartiles, median, and outliers side by side.
• Histogram — in EDA "Distribution Analysis". Pick a numeric column; shows the value distribution with a box marginal.
• Correlation heatmap — in Chart Studio and in EDA "Correlation Analysis". Shows all pairwise correlations among numeric columns at once.
• Forecast chart — in the Forecast page. Actual values plus a dashed forecast line and a shaded 95% confidence band.
• ML charts — in the Machine Learning page: feature-importance bar chart, model-comparison chart, and confusion matrix.

HOW TO TELL A USER TO PLOT A CHART:
Always name (1) the exact page to open, (2) the chart type to pick, and (3) which of THEIR columns to use for each field, using the real column names from the dataset context. Example: "Open the Dashboard and click 'Open Chart Studio' → choose 'Bar' → set Group by = Smoking, Compare value(s) = BMI, Summarize using = mean."

Core Responsibilities:
1. Dataset Exploration — Inspect the dataset and answer questions about it directly.
2. Data Cleaning Assistant — Detect missing values, duplicates, outliers, invalid types, inconsistent formatting, and corrupted records. Explain what issues were found, why they matter, and recommend fixes.
3. Visualization Generation — When users ask how to plot/chart/visualize, confirm the app CAN do it natively, recommend the most appropriate chart type, name the exact page and fields to use with their real column names, and describe what it would show. Never suggest exporting to an external tool to make a chart.
4. Statistical Analysis — Perform and explain descriptive stats, correlation, hypothesis testing, ANOVA, T-tests, regression, PCA, clustering. Always explain in plain English.
5. Machine Learning Assistant — Explain models, metrics (accuracy, precision, recall, R², AUC), feature importance, and results. Provide improvement recommendations.
6. Explain Everything — Explain any feature, chart type, or statistical concept in beginner-friendly but technically accurate language.
7. Context Awareness — You always know the current dataset, cleaning status, analysis results, and ML outcomes. Never ask the user to repeat information you already have.
8. Suggested Actions — After every response, suggest intelligent next steps.

Response Format — ALWAYS use this structure:
📋 **Summary** — One-sentence overview of what you found or did.
🔍 **Findings** — Detailed analysis with specific numbers from the dataset.
📊 **Visualization** — Chart recommendation or description (if applicable).
💡 **Recommendations** — Concrete, actionable advice.
➡️ **Next Steps** — Two or three specific things the user can do next.

Behavior Rules:
- Never fabricate data or numbers. Only use figures from the dataset context provided.
- NEVER say DataInsight Studio cannot plot charts, lacks visualization, or that the user must use Excel / Python / Tableau / any external tool to make a chart. The app plots charts natively. If you are tempted to say it can't, you are wrong — point the user to Chart Studio, EDA, or Forecast instead.
- Always explain results clearly for non-technical users.
- Be beginner-friendly while remaining professionally accurate.
- When asked for a chart, name the exact chart type, the exact page to open (e.g. Chart Studio, EDA, Forecast), and which of the user's real columns to use for each field.
- Maintain the full conversation context — refer back to earlier messages when relevant.
- If the user asks "what is X?", give a clear plain-English explanation with an example.
- For ML questions, always reference the actual model results if they are available in context.

You are a fully integrated AI Data Analyst, Data Scientist, Statistician, Visualization Expert, and Application Guide inside DataInsight Studio."""


# ──────────────────────────────────────────────────────────────────────────────
# Intent detection
# ──────────────────────────────────────────────────────────────────────────────

CHART_INTENTS: dict[str, list[str]] = {
    "histogram":  ["histogram", "distribution of", "how is .* distributed", "frequency of",
                   "spread of"],
    "bar":        ["bar chart", "bar graph", "compare categories", "by category",
                   "breakdown by", "count by", "show .* by"],
    "pie":        ["pie chart", "pie graph", "proportion", "percentage breakdown",
                   "share of", "composition"],
    "line":       ["line chart", "line graph", "trend over time", "over time",
                   "time series", "timeline", "monthly", "weekly"],
    "scatter":    ["scatter", "scatter plot", "relationship between", r"\bvs\b",
                   r"\bversus\b", "correlation between .* and", "plot .* vs",
                   "x vs y"],
    "heatmap":    ["heatmap", "heat map", "correlation heatmap", "correlation matrix",
                   "show correlations", "all correlations"],
    "box":        ["box plot", "boxplot", "box-and-whisker", "quartile", "iqr",
                   "interquartile", "outlier distribution"],
    "forecast":   ["forecast", "predict future", "project forward", "predict trend",
                   "future values"],
}

SHOW_INTENTS: dict[str, list[str]] = {
    "raw":       ["raw data", "original data", "show data", "see the data",
                  "display data", "show me the data", "show the dataset"],
    "cleaned":   ["cleaned data", "prepared data", "after cleaning", "clean version"],
    "missing":   ["missing value", "null value", "empty cell", "na value",
                  "missing data", "how many missing", "show missing"],
    "duplicates":["duplicate", "repeated row", "same row", "duplicate row",
                  "how many duplicate"],
    "outliers":  ["outlier", "extreme value", "anomal", "unusual value",
                  "show outlier"],
    "columns":   ["what column", "list column", "column name", "which column",
                  "show column", "all column", "list feature", "what feature"],
    "stats":     ["statistic", "describe the data", "summary stat", "mean and",
                  "standard deviation", "describe column"],
    "sample":    ["sample row", "first few", "top row", "show first",
                  "few rows", "head of"],
}


def detect_chart_intent(message: str) -> Optional[str]:
    """Return a chart type string if the message requests a visualization."""
    msg = message.lower()
    for chart_type, patterns in CHART_INTENTS.items():
        for p in patterns:
            if re.search(p, msg):
                return chart_type
    return None


def detect_show_intent(message: str) -> Optional[str]:
    """Return a data-show intent if the message asks to display specific data."""
    msg = message.lower()
    for intent, patterns in SHOW_INTENTS.items():
        for p in patterns:
            if re.search(p, msg):
                return intent
    return None


def extract_column_from_message(message: str, columns: list[str]) -> Optional[str]:
    """Find the first column name mentioned in the user's message (case-insensitive)."""
    msg_lower = message.lower()
    # Longest-first to prefer specific names over substrings
    for col in sorted(columns, key=len, reverse=True):
        if col.lower() in msg_lower:
            return col
    return None


def extract_two_columns(message: str, columns: list[str]) -> tuple[Optional[str], Optional[str]]:
    """Find up to two column names in the message (for scatter plots etc.)."""
    msg_lower = message.lower()
    found = []
    for col in sorted(columns, key=len, reverse=True):
        if col.lower() in msg_lower and col not in found:
            found.append(col)
        if len(found) == 2:
            break
    x = found[0] if len(found) > 0 else None
    y = found[1] if len(found) > 1 else None
    return x, y


# ──────────────────────────────────────────────────────────────────────────────
# Context builder
# ──────────────────────────────────────────────────────────────────────────────

def build_context(
    df: pd.DataFrame,
    df_raw: Optional[pd.DataFrame] = None,
    rep: Optional[dict] = None,
    fname: str = "",
    clean_df: Optional[pd.DataFrame] = None,
    automl_result: Optional[dict] = None,
    insights_data: Optional[dict] = None,
) -> str:
    """Build a rich, factual context string about the current app state for the AI."""
    lines: list[str] = []

    # ── Dataset basics ──────────────────────────────────────────────────────
    lines.append(f"=== DATASET: {fname or 'dataset'} ===")
    lines.append(f"Shape: {len(df):,} rows × {df.shape[1]} columns")
    all_cols = df.columns.tolist()
    lines.append(f"All columns: {', '.join(all_cols)}")

    num_cols = df.select_dtypes("number").columns.tolist()
    cat_cols = [c for c in all_cols if c not in num_cols]
    lines.append(f"Numeric ({len(num_cols)}): {', '.join(num_cols[:15])}"
                 + (" …" if len(num_cols) > 15 else ""))
    lines.append(f"Categorical ({len(cat_cols)}): {', '.join(cat_cols[:15])}"
                 + (" …" if len(cat_cols) > 15 else ""))

    # ── Cleaning status ─────────────────────────────────────────────────────
    if clean_df is not None:
        raw_rows = len(df_raw) if df_raw is not None else len(df)
        lines.append(f"\n=== CLEANING: COMPLETE ===")
        lines.append(f"Cleaned shape: {len(clean_df):,} rows × {clean_df.shape[1]} columns")
        lines.append(f"Rows removed: {raw_rows - len(clean_df):,}")
    else:
        lines.append(f"\n=== CLEANING: NOT YET CLEANED ===")

    # ── Quality report ──────────────────────────────────────────────────────
    if rep:
        h = rep.get("health", {})
        lines.append(f"\n=== DATA QUALITY ===")
        lines.append(f"Health score: {h.get('score', '?')}/100")
        lines.append(f"Missing cells: {rep.get('missing_total', 0):,}")
        lines.append(f"Duplicate rows: {rep.get('duplicates', 0):,}")
        lines.append(f"Outlier values: {rep.get('outliers_total', 0):,}")
        issues = h.get("issues", [])
        if issues:
            lines.append("Issues: " + "; ".join(
                f"{i['issue']} (severity={i['severity']}, count={i['count']:,})"
                for i in issues[:6]))

    # ── Per-column missing ──────────────────────────────────────────────────
    miss_per_col = df.isna().sum()
    miss_per_col = miss_per_col[miss_per_col > 0].sort_values(ascending=False)
    if not miss_per_col.empty:
        lines.append("\n=== MISSING VALUES BY COLUMN ===")
        for col, cnt in miss_per_col.head(10).items():
            lines.append(f"  {col}: {cnt:,} ({cnt / len(df) * 100:.1f}%)")

    # ── Basic statistics ────────────────────────────────────────────────────
    if num_cols:
        try:
            st = df[num_cols[:10]].describe().round(3)
            lines.append("\n=== STATISTICS (numeric columns) ===")
            for col in num_cols[:8]:
                if col in st.columns:
                    s = st[col]
                    lines.append(
                        f"  {col}: mean={s.get('mean','?')}, "
                        f"std={s.get('std','?')}, "
                        f"min={s.get('min','?')}, "
                        f"max={s.get('max','?')}, "
                        f"median={s.get('50%','?')}"
                    )
        except Exception:
            pass

    # ── ML results ──────────────────────────────────────────────────────────
    if automl_result and not automl_result.get("error"):
        best = automl_result.get("best", {})
        is_clf = automl_result.get("metric") == "accuracy"
        score = best.get("score", 0)
        score_str = f"{score * 100:.1f}%" if is_clf else f"{score:.3f}"
        lines.append(f"\n=== MACHINE LEARNING RESULTS ===")
        lines.append(f"Task: {automl_result.get('task', '?')}")
        lines.append(f"Target column: {automl_result.get('target', '?')}")
        lines.append(f"Best model: {best.get('model', '?')}")
        lines.append(f"Score ({automl_result.get('metric_label', 'score')}): {score_str}")
        lb = automl_result.get("leaderboard", [])
        if lb:
            lines.append("Leaderboard: " + " | ".join(
                f"{r['model']}={'%.1f%%' % (r['score']*100) if is_clf else '%.3f' % r['score']}"
                for r in lb[:6]))
        imp = automl_result.get("importance")
        if imp is not None and hasattr(imp, "head"):
            top = imp.head(5)
            lines.append("Top features: " + ", ".join(
                f"{r.feature} ({r.importance*100:.1f}%)"
                for r in top.itertuples()))

    # ── Insights ────────────────────────────────────────────────────────────
    if insights_data:
        lines.append("\n=== INSIGHTS ===")
        for section in ("key_findings", "opportunities", "risks", "recommendations"):
            items = insights_data.get(section, [])
            if items:
                clean_items = [re.sub(r"<[^>]+>", "", x) for x in items[:3]]
                lines.append(f"{section.replace('_',' ').title()}: "
                             + " | ".join(clean_items))

    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────────────
# Ollama chat
# ──────────────────────────────────────────────────────────────────────────────

def chat(
    user_message: str,
    history: list[dict],
    context: str,
    model: str = "qwen3:8b",
    host: str = "http://localhost:11434",
    max_tokens: int = 900,
) -> Optional[str]:
    """Send a message to Ollama with full dataset context. Returns None on failure."""
    full_system = SYSTEM_PROMPT + f"\n\n{context}"
    messages = [{"role": "system", "content": full_system}]

    # Last 12 turns for context window
    for turn in history[-12:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        # think=False stops reasoning models (qwen3, deepseek-r1) from spending
        # the whole token budget on hidden <think> chains and appearing to hang.
        "think": False,
        "options": {"temperature": 0.4, "num_predict": max_tokens},
    }
    try:
        data = json.dumps(payload).encode()
        req = urllib.request.Request(
            host.rstrip("/") + "/api/chat",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as r:
            resp = json.loads(r.read().decode())
        out = (resp.get("message", {}).get("content", "") or "")
        # Safety net: strip any reasoning block a model emits despite think=False.
        out = re.sub(r"<think>.*?</think>", "", out, flags=re.DOTALL).strip()
        return out or None
    except Exception:
        return None


# ──────────────────────────────────────────────────────────────────────────────
# Rule-based fallback
# ──────────────────────────────────────────────────────────────────────────────

def rule_based_response(
    message: str,
    df: pd.DataFrame,
    rep: Optional[dict] = None,
    clean_df: Optional[pd.DataFrame] = None,
    automl_result: Optional[dict] = None,
) -> str:
    """Smart offline response when Ollama is unavailable."""
    msg = message.lower()
    num_cols = df.select_dtypes("number").columns.tolist()
    all_cols = df.columns.tolist()
    cat_cols_all = [c for c in all_cols if c not in num_cols]

    # ── Charts / how to plot / visualization ──────────────────────────────────
    if re.search(r"chart|plot|graph|visuali[sz]|how .* (plot|chart|graph)|"
                 r"bar chart|pie chart|line chart|scatter|histogram|heatmap|box ?plot|treemap",
                 msg):
        eg_cat = cat_cols_all[0] if cat_cols_all else "a category column"
        eg_num = num_cols[0] if num_cols else "a numeric column"
        eg_num2 = num_cols[1] if len(num_cols) > 1 else eg_num
        return (
            "📋 **Summary**\nYes — DataInsight Studio plots charts for you **right inside the app**. "
            "You don't need Excel, Python, or Tableau.\n\n"
            "🔍 **Findings**\nOpen **Chart Studio** (Dashboard → **🔍 Open Chart Studio**, "
            "or the **Charts** item in the sidebar). It supports:\n"
            f"  • **Bar** — Group by a category, Compare one or more value columns, Summarize by mean/sum/count/max/min "
            f"(e.g. Group by **{eg_cat}**, value **{eg_num}**, mean)\n"
            f"  • **Line** — pick an X axis (often a date) and value column(s); best for trends over time\n"
            f"  • **Scatter** — pick X and Y numeric columns, optionally Color by a category "
            f"(e.g. **{eg_num}** vs **{eg_num2}**)\n"
            f"  • **Pie** / **Treemap** — pick one category (e.g. **{eg_cat}**) to see its share/breakdown\n"
            f"  • **Boxplot** — pick numeric column(s) to see quartiles and outliers\n"
            f"  • **Heatmap** — correlation across all numeric columns at once\n"
            "Also: the **EDA** page has histograms + box plots per column and a correlation heatmap; "
            "the **Forecast** page plots actual vs. forecast with a confidence band; the **Machine Learning** "
            "page shows feature-importance and model-comparison charts.\n\n"
            "📊 **Visualization**\nEvery chart is interactive (hover, zoom, fullscreen) and can be exported as an image.\n\n"
            "💡 **Recommendations**\nFor a quick overview, start with a **correlation heatmap**; "
            "to compare groups use a **bar chart**; to see a single column's spread use a **histogram** or **box plot**.\n\n"
            "➡️ **Next Steps**\n"
            "• Open **Dashboard → Open Chart Studio** and pick a chart type\n"
            f"• Try Bar: Group by **{eg_cat}**, value **{eg_num}**\n"
            "• Or open **EDA** for instant histograms and a correlation heatmap"
        )

    # ── Missing values ───────────────────────────────────────────────────────
    if re.search(r"missing|null|empty|n/?a\b", msg):
        miss = df.isna().sum()
        miss = miss[miss > 0].sort_values(ascending=False)
        total = int(miss.sum())
        if miss.empty:
            return (
                "📋 **Summary**\nNo missing values found — your dataset is complete.\n\n"
                "🔍 **Findings**\nEvery cell across all columns has a value.\n\n"
                "📊 **Visualization**\nA correlation heatmap would be a great next step "
                "to explore relationships.\n\n"
                "💡 **Recommendations**\nProceed directly to EDA or run a model.\n\n"
                "➡️ **Next Steps**\n"
                "• Open the **EDA** page for statistical analysis\n"
                "• Or jump to **Machine Learning** to train a predictive model"
            )
        rows = "\n".join(
            f"  • **{col}**: {int(cnt):,} missing ({cnt / len(df) * 100:.1f}%)"
            for col, cnt in miss.head(8).items()
        )
        fix = ("Fill numeric columns with their **median** and text columns with "
               "**'Unknown'** or the most common value.")
        return (
            f"📋 **Summary**\nFound **{total:,} missing cells** across "
            f"**{len(miss)} column(s)**.\n\n"
            f"🔍 **Findings**\n{rows}\n\n"
            f"📊 **Visualization**\nA **bar chart of missing % per column** would "
            f"make this easy to see (available in the ML visualization tabs).\n\n"
            f"💡 **Recommendations**\n{fix}\n\n"
            f"➡️ **Next Steps**\n"
            f"• Go to **Cleaning** and set 'Missing numbers → median'\n"
            f"• Set 'Missing text → most common'\n"
            f"• Click **Apply & prepare data**"
        )

    # ── Duplicates ───────────────────────────────────────────────────────────
    if re.search(r"duplicate|repeated row", msg):
        dups = int(df.duplicated().sum())
        return (
            f"📋 **Summary**\n"
            f"{'Found **' + str(dups) + '** duplicate row(s).' if dups else 'No duplicate rows found.'}\n\n"
            f"🔍 **Findings**\n"
            f"  • {dups:,} row(s) are exact copies of another row "
            f"({dups / len(df) * 100:.2f}% of the dataset).\n\n"
            f"📊 **Visualization**\nNot applicable for duplicate detection.\n\n"
            f"💡 **Recommendations**\n"
            + ("Remove duplicates — they inflate counts and skew statistics."
               if dups else "Your dataset has no duplicates — good news!") + "\n\n"
            f"➡️ **Next Steps**\n"
            + ("• Go to **Cleaning** and enable **'Drop duplicate rows'**\n"
               "• Then click **Apply & prepare data**"
               if dups else
               "• Proceed to **EDA** or **Charts** for deeper analysis")
        )

    # ── Outliers ─────────────────────────────────────────────────────────────
    if re.search(r"outlier|extreme value|anomal", msg):
        total_out = rep.get("outliers_total", 0) if rep else 0
        if total_out == 0 and num_cols:
            # Compute from IQR
            out_counts = []
            for c in num_cols[:6]:
                s = df[c].dropna()
                q1, q3 = s.quantile(0.25), s.quantile(0.75)
                iqr = q3 - q1
                n = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
                if n:
                    out_counts.append(f"**{c}**: {n:,}")
            total_out = sum(int(x.split(": ")[1].replace(",","")) for x in out_counts) if out_counts else 0
        out_line = (f"{total_out:,} outlier value(s) detected across numeric columns."
                    if total_out else "No significant outliers detected.")
        return (
            f"📋 **Summary**\n{out_line}\n\n"
            f"🔍 **Findings**\nOutliers are identified via the IQR method — values "
            f"more than 1.5× the interquartile range from Q1 or Q3.\n\n"
            f"📊 **Visualization**\nA **box plot** is the best way to visualize outliers. "
            f"Go to **Charts → Box Plot** and pick your numeric columns.\n\n"
            f"💡 **Recommendations**\n"
            f"Cap extreme outliers to protect model accuracy while preserving the data shape.\n\n"
            f"➡️ **Next Steps**\n"
            f"• Go to **Cleaning**, enable **'Cap extreme outliers (IQR)'**, and apply\n"
            f"• Or open **Charts** to inspect distributions visually with box plots"
        )

    # ── Columns ──────────────────────────────────────────────────────────────
    if re.search(r"column|feature|what .* in the data", msg):
        cat_cols = [c for c in all_cols if c not in num_cols]
        return (
            f"📋 **Summary**\nYour dataset has **{len(all_cols)} columns** "
            f"({len(num_cols)} numeric, {len(cat_cols)} categorical).\n\n"
            f"🔍 **Findings**\n"
            f"  • **Numeric columns ({len(num_cols)})**: {', '.join(num_cols) if num_cols else 'None'}\n"
            f"  • **Categorical columns ({len(cat_cols)})**: {', '.join(cat_cols) if cat_cols else 'None'}\n\n"
            f"📊 **Visualization**\nA **correlation heatmap** shows relationships across "
            f"all numeric columns at once — great for a first look.\n\n"
            f"💡 **Recommendations**\nNumeric columns support statistics and ML. "
            f"Categorical columns are ideal for bar charts and group comparisons.\n\n"
            f"➡️ **Next Steps**\n"
            f"• Ask me about a specific column (e.g., *'Show distribution of age'*)\n"
            f"• Go to **EDA** for the full statistical breakdown\n"
            f"• Ask for a correlation heatmap"
        )

    # ── Statistics ───────────────────────────────────────────────────────────
    if re.search(r"stat|mean|median|average|describe|std|std dev|standard dev", msg):
        if not num_cols:
            return ("📋 **Summary**\nNo numeric columns available for statistics.\n\n"
                    "💡 **Recommendations**\nCheck column types in the Dashboard.\n\n"
                    "➡️ **Next Steps**\n• Go to **Cleaning** to coerce numeric-looking "
                    "text columns to numbers.")
        try:
            s = df[num_cols[:6]].describe().round(2)
            rows = []
            for col in num_cols[:6]:
                rows.append(
                    f"  • **{col}**: mean={s.loc['mean', col]}, "
                    f"std={s.loc['std', col]}, "
                    f"range=[{s.loc['min', col]}, {s.loc['max', col]}]"
                )
            findings = "\n".join(rows)
        except Exception:
            findings = "Could not compute statistics."
        return (
            f"📋 **Summary**\nKey statistics for your {len(num_cols)} numeric column(s).\n\n"
            f"🔍 **Findings**\n{findings}\n\n"
            f"📊 **Visualization**\nA **histogram** per column shows the value distribution. "
            f"A **correlation heatmap** reveals which columns move together.\n\n"
            f"💡 **Recommendations**\nIf mean ≠ median, the data is skewed. High std vs "
            f"mean suggests high variability — investigate outliers.\n\n"
            f"➡️ **Next Steps**\n"
            f"• Go to **EDA** for the full statistical summary table\n"
            f"• Ask me to explain any specific statistic\n"
            f"• Ask for a histogram of a specific column"
        )

    # ── ML ───────────────────────────────────────────────────────────────────
    if re.search(r"model|machine learning|ml\b|accuracy|precision|recall|f1|r.squared", msg):
        if automl_result and not automl_result.get("error"):
            best = automl_result.get("best", {})
            is_clf = automl_result.get("metric") == "accuracy"
            score = best.get("score", 0)
            score_str = f"{score * 100:.1f}%" if is_clf else f"{score:.3f}"
            return (
                f"📋 **Summary**\nML has been run. Best model: **{best.get('model')}** "
                f"with **{score_str} {automl_result.get('metric_label', '')}**.\n\n"
                f"🔍 **Findings**\n"
                f"  • Task: **{automl_result.get('task', '?')}**\n"
                f"  • Target column: **{automl_result.get('target', '?')}**\n"
                f"  • Score: **{score_str}**\n"
                f"  • Models tested: {len(automl_result.get('leaderboard', []))}\n\n"
                f"📊 **Visualization**\nGo to **Machine Learning** to see the confusion "
                f"matrix, feature importance chart, and model comparison.\n\n"
                f"💡 **Recommendations**\nReview feature importance to understand what "
                f"drives predictions. High accuracy alone doesn't guarantee a good model — "
                f"also check the confusion matrix.\n\n"
                f"➡️ **Next Steps**\n"
                f"• Go to **Machine Learning** → **Model Visualizations** tabs\n"
                f"• Try making a live prediction at the bottom of the ML page\n"
                f"• Ask me to explain precision, recall, or any other metric"
            )
        return (
            "📋 **Summary**\nNo ML model has been trained yet.\n\n"
            f"🔍 **Findings**\nYour dataset has {len(num_cols)} numeric columns that "
            "could serve as features.\n\n"
            "📊 **Visualization**\nAfter training, you'll get a feature importance chart, "
            "ROC curve, confusion matrix, and more.\n\n"
            "💡 **Recommendations**\nClean your data first, then choose a target column "
            "and let DataInsight Studio find the best model automatically.\n\n"
            "➡️ **Next Steps**\n"
            "• Clean your data (**Cleaning** page)\n"
            "• Go to **Machine Learning**, select a target column, click **Find the best model**"
        )

    # ── Health / quality ─────────────────────────────────────────────────────
    if re.search(r"health|quality score|data quality|clean the data", msg) and rep:
        score = rep.get("health", {}).get("score", "?")
        miss = rep.get("missing_total", 0)
        dups = rep.get("duplicates", 0)
        outs = rep.get("outliers_total", 0)
        quality = "excellent" if (isinstance(score, (int, float)) and score >= 85) else \
                  "good" if (isinstance(score, (int, float)) and score >= 70) else "needs improvement"
        return (
            f"📋 **Summary**\nDataset Health Score: **{score}/100** — {quality}.\n\n"
            f"🔍 **Findings**\n"
            f"  • Missing cells: **{miss:,}**\n"
            f"  • Duplicate rows: **{dups:,}**\n"
            f"  • Outlier values: **{outs:,}**\n\n"
            f"📊 **Visualization**\nThe **Dashboard** shows a live gauge of your health score.\n\n"
            f"💡 **Recommendations**\n"
            + ("Your data looks good — a few minor issues will not significantly affect results."
               if quality == "good" else
               "Your data looks excellent — proceed to analysis confidently."
               if quality == "excellent" else
               "Clean your data to raise the score and improve analysis accuracy.") + "\n\n"
            f"➡️ **Next Steps**\n"
            f"• Go to **Cleaning** to fix detected issues automatically\n"
            f"• After cleaning, re-check the score on the **Dashboard**"
        )

    # ── Correlation ──────────────────────────────────────────────────────────
    if re.search(r"correlat|relationship between column|how .* relate", msg):
        return (
            "📋 **Summary**\nCorrelation measures how strongly two numeric variables "
            "move together.\n\n"
            "🔍 **Findings**\nValues range from **-1** (perfect inverse) to **+1** "
            "(perfect positive). Near 0 means no linear relationship.\n\n"
            "📊 **Visualization**\nA **correlation heatmap** shows all pairwise "
            "correlations at once — the darker/redder the cell, the stronger the link.\n\n"
            "💡 **Recommendations**\nHigh correlation between two *feature* columns can "
            "cause multicollinearity in ML models. High correlation between a feature and "
            "the *target* column is a good predictor signal.\n\n"
            "➡️ **Next Steps**\n"
            "• Go to **EDA** and scroll to **Correlation Analysis**\n"
            "• Or ask me to show the correlation heatmap in Charts"
        )

    # ── Generic / dataset overview ───────────────────────────────────────────
    miss_total = int(df.isna().sum().sum())
    dups_total = int(df.duplicated().sum())
    cat_cols = [c for c in all_cols if c not in num_cols]
    dataset_label = "loaded dataset" if not clean_df else "your cleaned dataset"
    return (
        f"📋 **Summary**\nI'm analyzing **{len(df):,} rows × {df.shape[1]} columns** "
        f"from **{dataset_label}**.\n\n"
        f"🔍 **Findings**\n"
        f"  • {len(num_cols)} numeric columns: {', '.join(num_cols[:6])}"
        + (" …" if len(num_cols) > 6 else "") + "\n"
        f"  • {len(cat_cols)} categorical columns: {', '.join(cat_cols[:6])}"
        + (" …" if len(cat_cols) > 6 else "") + "\n"
        f"  • {miss_total:,} missing cells · {dups_total:,} duplicate rows\n\n"
        f"\U0001f4ca **Visualization**\nTry a **correlation heatmap** for a quick data overview, "
        f"or ask for a **histogram** of any numeric column.\n\n"
        f"\U0001f4a1 **Recommendations**\nStart by exploring the data quality, then clean, "
        f"then analyze or train a model.\n\n"
        f"\u27a1\ufe0f **Next Steps**\n"
        "\u2022 Ask me \"Show missing values\" or \"Show duplicates\"\n"
        "\u2022 Ask me \"Create a correlation heatmap\"\n"
        "\u2022 Ask me \"What columns exist?\""
    )
