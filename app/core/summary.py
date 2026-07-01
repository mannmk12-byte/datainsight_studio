"""
Narrative generation — turns a dataset (and individual charts) into plain-English
storytelling for the report. Fully offline, rule-based.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import eda


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------
def _clean_name(fname: str | None) -> str:
    if not fname:
        return "the uploaded dataset"
    stem = re.sub(r"\.(csv|xlsx|xls)$", "", str(fname), flags=re.I)
    stem = re.sub(r"[_\-]+", " ", stem).strip()
    return stem or "the uploaded dataset"


def _col_kind(s: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"
    nun = s.nunique(dropna=True)
    if nun <= max(20, int(len(s) * 0.05)):
        return "categorical"
    return "text"


def _fmt(v) -> str:
    if isinstance(v, (int, np.integer)):
        return f"{v:,}"
    if isinstance(v, (float, np.floating)):
        if np.isnan(v):
            return "—"
        return f"{v:,.2f}"
    return str(v)


# ----------------------------------------------------------------------
# Dataset-level narrative
# ----------------------------------------------------------------------
def describe_dataset(df: pd.DataFrame, fname: str | None = None) -> dict:
    """Return a deep, plain-English description of the dataset."""
    rows, cols = df.shape
    name = _clean_name(fname)

    kinds = {c: _col_kind(df[c]) for c in df.columns}
    num_cols = [c for c, k in kinds.items() if k in ("numeric", "boolean")]
    cat_cols = [c for c, k in kinds.items() if k == "categorical"]
    date_cols = [c for c, k in kinds.items() if k == "datetime"]
    # also catch string-encoded dates
    for c in eda.detect_datetime_cols(df):
        if c not in date_cols:
            date_cols.append(c)
            kinds[c] = "datetime"
    text_cols = [c for c, k in kinds.items() if k == "text" and c not in date_cols]

    # ---- "About" paragraph ----
    subject_hint = ", ".join(list(df.columns[:4]))
    about = (
        f"This report analyses <b>{name}</b>, a dataset of "
        f"<b>{rows:,} records</b> described by <b>{cols} columns</b> "
        f"({df.size:,} individual data points in total). "
    )
    if date_cols:
        try:
            d = pd.to_datetime(df[date_cols[0]], errors="coerce").dropna()
            if not d.empty:
                about += (
                    f"The records span from "
                    f"<b>{d.min():%d %b %Y}</b> to <b>{d.max():%d %b %Y}</b>, "
                    f"making this a time-based dataset suitable for trend analysis. "
                )
        except Exception:
            pass
    about += (
        f"Based on its fields ({subject_hint}"
        f"{'…' if cols > 4 else ''}), it captures a mix of measurable quantities "
        f"and descriptive attributes that together describe each record in detail."
    )

    # ---- "Composition" paragraph ----
    parts = []
    if num_cols:
        parts.append(f"<b>{len(num_cols)} numeric measure(s)</b> "
                     f"({', '.join(num_cols[:5])}{'…' if len(num_cols) > 5 else ''})")
    if cat_cols:
        parts.append(f"<b>{len(cat_cols)} categorical dimension(s)</b> "
                     f"({', '.join(cat_cols[:5])}{'…' if len(cat_cols) > 5 else ''})")
    if date_cols:
        parts.append(f"<b>{len(date_cols)} date/time field(s)</b> "
                     f"({', '.join(date_cols[:3])})")
    if text_cols:
        parts.append(f"<b>{len(text_cols)} free-text / identifier field(s)</b>")
    composition = (
        "The dataset is made up of " + "; ".join(parts) + ". "
        "Numeric measures are what you typically aggregate and chart, while "
        "categorical dimensions are the lenses you slice those measures by."
    )

    # ---- completeness ----
    miss = int(df.isna().sum().sum())
    miss_pct = miss / (df.size or 1) * 100
    if miss == 0:
        completeness = ("The dataset is fully populated — no missing values were "
                        "detected, so every record is complete and ready to analyse.")
    else:
        worst = df.isna().mean().sort_values(ascending=False)
        worst = worst[worst > 0].head(3)
        worst_txt = ", ".join(f"{c} ({p*100:.0f}%)" for c, p in worst.items())
        completeness = (
            f"Roughly <b>{miss_pct:.1f}%</b> of all cells are empty "
            f"({miss:,} missing values). The most affected columns are {worst_txt}. "
            "These gaps are accounted for in the analysis below."
        )

    # ---- per-column table rows: [name, type, description] ----
    col_rows = []
    for c in df.columns:
        k = kinds[c]
        s = df[c]
        if k in ("numeric", "boolean"):
            sd = pd.to_numeric(s, errors="coerce").dropna()
            if sd.empty:
                desc = "numeric, no valid values"
            else:
                desc = (f"ranges {_fmt(sd.min())}–{_fmt(sd.max())}, "
                        f"avg {_fmt(sd.mean())}")
        elif k == "datetime":
            d = pd.to_datetime(s, errors="coerce").dropna()
            desc = (f"{d.min():%d %b %Y} → {d.max():%d %b %Y}"
                    if not d.empty else "date/time values")
        elif k == "categorical":
            nun = s.nunique(dropna=True)
            top = s.dropna().astype(str).value_counts()
            lead = f"; top: '{top.index[0]}'" if not top.empty else ""
            desc = f"{nun} categories{lead}"
        else:
            desc = f"{s.nunique(dropna=True):,} distinct text values"
        mp = s.isna().mean() * 100
        if mp > 0:
            desc += f"; {mp:.0f}% missing"
        col_rows.append([str(c), k, desc])

    return {
        "name": name,
        "about": about,
        "composition": composition,
        "completeness": completeness,
        "columns": col_rows,
        "num_cols": num_cols,
        "cat_cols": cat_cols,
        "date_cols": date_cols,
    }


# ----------------------------------------------------------------------
# Chart-level storytelling
# ----------------------------------------------------------------------
def narrate_chart(spec: dict, table: pd.DataFrame, df: pd.DataFrame) -> str:
    """Produce a plain-English story describing a single chart."""
    t = spec.get("type")
    try:
        if t == "Bar":
            return _story_bar(spec, table)
        if t == "Line":
            return _story_line(spec, table)
        if t == "Scatter":
            return _story_scatter(spec, df)
        if t in ("Pie", "Treemap"):
            return _story_share(spec, table)
        if t == "Boxplot":
            return _story_box(spec, df)
        if t == "Histogram":
            return _story_hist(spec, df)
        if t == "Heatmap":
            return _story_heatmap(df)
    except Exception:
        pass
    return ("This chart visualises a slice of the dataset selected in Chart "
            "Studio. Review it alongside the figures above for context.")


def _story_bar(spec, table) -> str:
    x = spec["x"]
    ys = spec.get("ys") or [spec.get("y")]
    y = ys[0]
    agg = spec.get("agg", "value")
    d = table[[x, y]].dropna().copy().sort_values(y, ascending=False)
    if d.empty:
        return f"This bar chart compares the {agg} of {y} across {x}."
    n = len(d)
    top_cat, top_val = d.iloc[0][x], d.iloc[0][y]
    low_cat, low_val = d.iloc[-1][x], d.iloc[-1][y]
    avg, total = d[y].mean(), d[y].sum()

    txt = (f"<b>What it shows.</b> This bar chart ranks the <b>{agg} of {y}</b> for "
           f"each <b>{x}</b>, covering {n} group(s). <b>{top_cat}</b> leads at "
           f"{_fmt(top_val)}")
    if n > 1:
        sec = d.iloc[1]
        txt += f", followed by <b>{sec[x]}</b> at {_fmt(sec[y])}"
    txt += (f", while <b>{low_cat}</b> trails at {_fmt(low_val)}. The group average "
            f"is {_fmt(avg)}")
    if agg in ("sum", "count") and total:
        txt += f", and {top_cat} alone represents {top_val / total * 100:.1f}% of the combined total"
    txt += ". "

    txt += "<b>What it means.</b> "
    if low_val and not pd.isna(low_val) and low_val != 0:
        ratio = top_val / low_val
        if ratio > 1.5:
            txt += (f"The leader is about <b>{ratio:.1f}×</b> the smallest group — a "
                    f"wide gap showing results are concentrated at the top. It's worth "
                    f"learning what makes {top_cat} succeed and why {low_cat} lags. ")
        elif ratio > 1.15:
            txt += (f"There is a moderate spread (the top is {ratio:.1f}× the bottom), "
                    f"so the leaders are pulling ahead but the field is still competitive. ")
        else:
            txt += ("Values sit in a narrow band, so performance is broadly even and no "
                    "single group dominates. ")
    if len(ys) > 1:
        txt += (f"The chart also lays {len(ys)} measures side by side "
                f"({', '.join(map(str, ys))}), so you can compare them at a glance and "
                f"spot where they agree or diverge.")
    return txt


def _story_line(spec, table) -> str:
    x = spec["x"]
    ys = spec.get("ys") or [spec.get("y")]
    y = ys[0]
    d = table[[x, y]].dropna()
    if len(d) < 2:
        return f"This line chart tracks {y} over {x}."
    first, last = d[y].iloc[0], d[y].iloc[-1]
    mn, mx, avg = d[y].min(), d[y].max(), d[y].mean()
    peak_x = d.loc[d[y].idxmax(), x]
    trough_x = d.loc[d[y].idxmin(), x]
    change = (((last - first) / abs(first)) * 100
              if first not in (0, None) and not pd.isna(first) and first != 0 else None)
    direction = ("an overall upward" if last > first else
                 "an overall downward" if last < first else "a broadly flat")

    txt = (f"<b>What it shows.</b> This line chart follows <b>{y}</b> across "
           f"<b>{x}</b> over {len(d)} points. It traces {direction} path, moving from "
           f"{_fmt(first)} at the start to {_fmt(last)} at the end")
    if change is not None:
        txt += f" — a net change of <b>{change:+.1f}%</b>"
    txt += (f". It peaks at {_fmt(mx)} (around {peak_x}) and bottoms out at "
            f"{_fmt(mn)} (around {trough_x}), averaging {_fmt(avg)} across the period. ")

    txt += "<b>What it means.</b> "
    swing = (mx - mn) / avg * 100 if avg else 0
    if swing > 60:
        txt += ("The large swing between the high and low points signals real "
                "volatility, so individual jumps should be read with caution and the "
                "longer trend trusted more than any single move. ")
    else:
        txt += ("Movement is fairly steady, which makes the overall trend more "
                "reliable and easier to project forward. ")
    if len(ys) > 1:
        txt += (f"Multiple series ({', '.join(map(str, ys))}) are overlaid so their "
                f"trajectories can be compared directly.")
    return txt


def _story_scatter(spec, df) -> str:
    x, y = spec["x"], spec["y"]
    d = df[[x, y]].dropna()
    if len(d) < 3:
        return f"This scatter plot examines the relationship between {x} and {y}."
    r = d[x].corr(d[y])
    r2 = r * r
    strength = ("a strong" if abs(r) >= 0.7 else "a moderate" if abs(r) >= 0.4
                else "a weak" if abs(r) >= 0.2 else "essentially no")
    direction = "positive" if r > 0 else "negative"

    txt = (f"<b>What it shows.</b> This scatter plot maps <b>{y}</b> against "
           f"<b>{x}</b> across {len(d):,} records, revealing <b>{strength} "
           f"{direction}</b> relationship with a correlation of r = {r:.2f}")
    if abs(r) >= 0.2:
        txt += (f". That means roughly <b>{r2 * 100:.0f}%</b> of the variation in {y} "
                f"moves together with {x}. ")
    else:
        txt += ". "

    txt += "<b>What it means.</b> "
    if abs(r) >= 0.4:
        verb = "tends to rise" if r > 0 else "tends to fall"
        txt += (f"In practical terms, as {x} increases, {y} {verb}, so {x} is a useful "
                f"signal when estimating or targeting {y}. ")
    else:
        txt += (f"Because the link is weak, {x} on its own is a poor predictor of {y} — "
                f"other factors are likely doing the heavy lifting. ")
    if spec.get("color") and spec["color"] not in (None, "None"):
        txt += (f"Points are coloured by <b>{spec['color']}</b>, which helps reveal "
                f"whether separate sub-groups follow different patterns.")
    else:
        txt += "Watch for stray points far from the main cloud — they can distort the trend."
    return txt


def _story_share(spec, table) -> str:
    x = spec["x"]
    cols = list(table.columns)
    name_col, val_col = cols[0], cols[-1]
    d = table.copy()
    total = d[val_col].sum()
    if total == 0:
        return f"This chart shows the composition of {x}."
    d = d.sort_values(val_col, ascending=False)
    n = len(d)
    top_name = d.iloc[0][name_col]
    top_share = d.iloc[0][val_col] / total * 100
    top3 = d.head(3)[val_col].sum() / total * 100

    txt = (f"<b>What it shows.</b> This chart breaks down how <b>{x}</b> is composed "
           f"across {n} categories. <b>{top_name}</b> is the largest slice at "
           f"<b>{top_share:.1f}%</b>, and the top three together make up "
           f"<b>{top3:.1f}%</b> of the whole. ")
    txt += "<b>What it means.</b> "
    if top_share > 50:
        txt += (f"Because one category holds more than half of everything, {x} is "
                f"highly concentrated — {top_name} effectively drives the overall "
                f"picture and deserves the most attention.")
    elif top3 > 75:
        txt += ("A handful of categories dominate while the rest form a long tail, so "
                "effort is usually best focused on those few leaders.")
    else:
        txt += ("The shares are relatively balanced, so no single category carries the "
                "result on its own and a broad view is warranted.")
    return txt


def _story_box(spec, df) -> str:
    ys = spec.get("ys") or []
    if not ys:
        return "This boxplot shows the spread of the selected columns."
    parts, spreads = [], {}
    for c in ys[:5]:
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if s.empty:
            continue
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        out = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
        spreads[c] = iqr / (abs(s.median()) or 1)
        parts.append(f"<b>{c}</b> has a median of {_fmt(s.median())}, with the middle "
                     f"half of values between {_fmt(q1)} and {_fmt(q3)} and {out} outlier(s)")
    txt = ("<b>What it shows.</b> This boxplot compares the typical value, the spread, "
           "and the outliers of each selected measure. " + "; ".join(parts) + ". ")
    if spreads:
        widest = max(spreads, key=spreads.get)
        txt += (f"<b>What it means.</b> <b>{widest}</b> is the most variable of these, "
                f"so its average is the least dependable as a single summary and its "
                f"outliers are worth a closer look before drawing conclusions.")
    return txt


def _story_hist(spec, df) -> str:
    x = spec["x"]
    s = pd.to_numeric(df[x], errors="coerce").dropna()
    if s.empty:
        return f"This histogram shows the distribution of {x}."
    from scipy import stats as scistats
    skew = scistats.skew(s) if len(s) > 2 else 0
    mean, median = s.mean(), s.median()
    shape = ("right-skewed, with a long tail of high values pulling the average up"
             if skew > 0.5 else
             "left-skewed, with a long tail of low values pulling the average down"
             if skew < -0.5 else "roughly symmetric and bell-shaped")

    txt = (f"<b>What it shows.</b> This histogram shows how <b>{x}</b> is distributed "
           f"across {len(s):,} records. The shape is <b>{shape}</b>. Values centre on a "
           f"median of {_fmt(median)} (mean {_fmt(mean)}) and span from {_fmt(s.min())} "
           f"to {_fmt(s.max())}. ")
    gap = abs(mean - median) / (abs(median) or 1) * 100
    txt += "<b>What it means.</b> "
    if gap > 10:
        txt += (f"The {gap:.0f}% gap between the mean and median confirms the skew, so "
                f"the median is the fairer 'typical' value to quote and a few extreme "
                f"records are stretching the average. ")
    else:
        txt += ("The mean and median are close, so the average is a fair stand-in for a "
                "typical record. ")
    txt += "The tallest bars mark the most common ranges; sparse bars at the edges are the rare cases."
    return txt


def _story_heatmap(df) -> str:
    tops = eda.top_correlations(df, 8)
    if not tops:
        return "This heatmap shows correlations between numeric columns."
    a, b, v = tops[0]
    strong = [p for p in tops if abs(p[2]) >= 0.5]
    negs = [p for p in tops if p[2] < 0]

    txt = (f"<b>What it shows.</b> This correlation heatmap shows how the numeric "
           f"columns move together, on a scale from -1 (they move oppositely) through 0 "
           f"(unrelated) to +1 (they move in lockstep). The strongest link is between "
           f"<b>{a}</b> and <b>{b}</b> (r = {v:.2f}). ")
    if strong:
        txt += f"In total, {len(strong)} pair(s) show a notable relationship (|r| ≥ 0.5). "
    if negs:
        na, nb, nv = negs[0]
        txt += (f"The clearest inverse link is {na} vs {nb} (r = {nv:.2f}), where one "
                f"tends to rise as the other falls. ")
    txt += ("<b>What it means.</b> Strongly correlated measures are good candidates for "
            "prediction, but remember that correlation alone doesn't prove causation — "
            "a third factor may drive both.")
    return txt
