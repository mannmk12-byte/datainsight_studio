"""
Static chart image renderer for the PDF report.

Uses matplotlib (Agg backend) — reliable and offline, unlike Plotly+kaleido which
hangs on many Windows PCs. The styling here is matched as closely as possible to
the interactive Chart Studio charts: the same vibrant palette, value-gradient
single-series bars, a full box border, light gridlines, a centred bold title and
a legend below the plot.

`render()` returns PNG bytes, or None if matplotlib is unavailable or the chart
type isn't supported (the report then shows the written story only).
"""
from __future__ import annotations

import io

# Matches ui/charts.py
SEQ = ["#6366F1", "#06B6D4", "#10B981", "#F59E0B", "#EF4444",
       "#EC4899", "#8B5CF6", "#14B8A6", "#F97316", "#3B82F6"]
GRAD = ["#22D3EE", "#6366F1", "#7C3AED"]
INK = "#1A1A2E"
GRID = "#EEF0F6"
BORDER = "#D7D7E5"


def render(spec: dict, table=None, df=None) -> bytes | None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LinearSegmentedColormap
        import numpy as np
        import pandas as pd
    except Exception:
        return None

    t = spec.get("type")
    fig, ax = plt.subplots(figsize=(9.2, 5.4), dpi=140)
    cmap = LinearSegmentedColormap.from_list("grad", GRAD)
    cartesian = t in ("Bar", "Line", "Scatter", "Histogram")
    wants_legend = t in ("Bar", "Line", "Scatter")
    try:
        if t == "Bar":
            _bar(ax, spec, table, np, cmap)
        elif t == "Line":
            _line(ax, spec, table)
        elif t == "Scatter":
            _scatter(ax, spec, df)
        elif t in ("Pie", "Treemap"):
            _pie(ax, spec, table)
        elif t == "Boxplot":
            _box(ax, spec, df, pd)
        elif t == "Histogram":
            _hist(ax, spec, df, pd)
        elif t == "Heatmap":
            _heatmap(fig, ax, df, np)
        else:
            plt.close(fig)
            return None

        # ---- common premium styling (mirrors Chart Studio) ----
        ax.set_title(spec.get("title", ""), fontsize=14, fontweight="bold",
                     color=INK, pad=14)
        if cartesian:
            for s in ax.spines.values():           # full box border
                s.set_color(BORDER)
                s.set_linewidth(1)
            ax.grid(True, color=GRID, linewidth=1)
            ax.set_axisbelow(True)
            ax.tick_params(colors=INK, labelsize=9)
            ax.xaxis.label.set_color(INK)
            ax.yaxis.label.set_color(INK)
        if wants_legend:
            h, l = ax.get_legend_handles_labels()
            if h:
                ax.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, -0.16),
                          ncol=min(len(h), 4), frameon=False, fontsize=9)

        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        try:
            plt.close(fig)
        except Exception:
            pass
        return None


def _bar(ax, spec, table, np, cmap):
    x = spec["x"]
    ys = [y for y in (spec.get("ys") or [spec.get("y")]) if y is not None]
    cats = table[x].astype(str).tolist()
    idx = np.arange(len(cats))
    if len(ys) == 1:
        vals = np.asarray(table[ys[0]].values, dtype=float)
        rng = np.nanmax(vals) - np.nanmin(vals)
        norm = (vals - np.nanmin(vals)) / (rng if rng else 1.0)
        colors = [cmap(float(v)) for v in np.nan_to_num(norm)]
        ax.bar(idx, vals, 0.68, color=colors)
        ax.set_xticks(idx)
        ax.set_ylabel(str(ys[0]))
    else:
        n = len(ys)
        width = 0.8 / n
        for i, y in enumerate(ys):
            ax.bar(idx + i * width, table[y].values, width,
                   label=str(y), color=SEQ[i % len(SEQ)])
        ax.set_xticks(idx + width * (n - 1) / 2)
        ax.set_ylabel(", ".join(map(str, ys)))
    ax.set_xticklabels(cats, rotation=30, ha="right", fontsize=9)
    ax.set_xlabel(str(x))


def _line(ax, spec, table):
    x = spec["x"]
    ys = [y for y in (spec.get("ys") or [spec.get("y")]) if y is not None]
    for i, y in enumerate(ys):
        ax.plot(table[x], table[y], marker="o", markersize=4, linewidth=2.5,
                color=SEQ[i % len(SEQ)], markeredgecolor="white",
                markeredgewidth=1, label=str(y))
    ax.set_xlabel(str(x))
    ax.set_ylabel(", ".join(map(str, ys)))
    for lbl in ax.get_xticklabels():
        lbl.set_rotation(30)
        lbl.set_ha("right")


def _scatter(ax, spec, df):
    x, y = spec["x"], spec["y"]
    color = spec.get("color")
    use = color not in (None, "None")
    d = df[[x, y] + ([color] if use else [])].dropna()
    if use:
        for i, (k, g) in enumerate(d.groupby(color)):
            ax.scatter(g[x], g[y], s=26, alpha=0.82, color=SEQ[i % len(SEQ)],
                       edgecolor="white", linewidth=0.6, label=str(k))
    else:
        ax.scatter(d[x], d[y], s=26, alpha=0.82, color=SEQ[0],
                   edgecolor="white", linewidth=0.6)
    ax.set_xlabel(str(x))
    ax.set_ylabel(str(y))


def _pie(ax, spec, table):
    cols = list(table.columns)
    name_col, val_col = cols[0], cols[-1]
    vals = list(table[val_col].values)
    labels = table[name_col].astype(str).tolist()
    top = max(vals) if vals else 0
    explode = [0.06 if v == top else 0 for v in vals]
    ax.pie(vals, labels=labels, autopct="%1.0f%%", startangle=90,
           pctdistance=0.78, labeldistance=1.06, explode=explode,
           colors=[SEQ[i % len(SEQ)] for i in range(len(vals))],
           wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2),
           textprops={"fontsize": 9, "color": INK})
    ax.axis("equal")


def _box(ax, spec, df, pd):
    ys = spec.get("ys") or []
    data, labels = [], []
    for c in ys:
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if not s.empty:
            data.append(s.values)
            labels.append(str(c))
    bp = ax.boxplot(data, labels=labels, patch_artist=True,
                    medianprops=dict(color=INK, linewidth=1.4))
    for i, box in enumerate(bp["boxes"]):
        box.set_facecolor(SEQ[i % len(SEQ)])
        box.set_alpha(0.65)
        box.set_edgecolor(INK)
    ax.set_ylabel("Value")
    ax.grid(True, axis="y", color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_color(BORDER)


def _hist(ax, spec, df, pd):
    x = spec["x"]
    s = pd.to_numeric(df[x], errors="coerce").dropna()
    ax.hist(s, bins=40, color="#6366F1", alpha=0.9, edgecolor="white", linewidth=0.6)
    ax.set_xlabel(str(x))
    ax.set_ylabel("Count")


def _heatmap(fig, ax, df, np):
    from matplotlib.colors import LinearSegmentedColormap
    num = df.select_dtypes("number")
    corr = num.corr(numeric_only=True)
    cmap = LinearSegmentedColormap.from_list("rwi", ["#EF4444", "#FFFFFF", "#6366F1"])
    im = ax.imshow(corr.values, cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr.columns)))
    ax.set_xticklabels(corr.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(corr.columns)))
    ax.set_yticklabels(corr.columns, fontsize=8)
    for i in range(len(corr.columns)):
        for j in range(len(corr.columns)):
            ax.text(j, i, f"{corr.values[i, j]:.2f}", ha="center", va="center",
                    fontsize=7, color=INK)
    fig.colorbar(im, ax=ax, shrink=0.85)


# ── ML-specific chart renderers ────────────────────────────────────────────────

def render_ml_importance(imp_df, title: str = "Most Influential Features") -> "bytes | None":
    """Polished horizontal bar chart for feature importance.

    Returns PNG bytes, or None if matplotlib is unavailable.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.colors import LinearSegmentedColormap
        from matplotlib.patches import FancyBboxPatch
        import numpy as np
    except Exception:
        return None

    try:
        df = imp_df.head(12).copy().sort_values("importance", ascending=True)
        features = df["feature"].astype(str).tolist()
        vals = df["importance"].values.astype(float)
        n = len(df)

        fig_h = max(3.8, n * 0.48 + 1.6)
        fig, ax = plt.subplots(figsize=(9.4, fig_h), dpi=150)
        fig.patch.set_facecolor("white")
        ax.set_facecolor("#FAFAFA")

        cmap = LinearSegmentedColormap.from_list("grad", GRAD)
        rng = float(np.nanmax(vals) - np.nanmin(vals))
        norm_v = (vals - np.nanmin(vals)) / (rng if rng else 1.0)
        bar_colors = [cmap(float(v)) for v in norm_v]

        bars = ax.barh(features, vals, color=bar_colors, height=0.60,
                       edgecolor="white", linewidth=0.8)

        max_val = float(np.nanmax(vals))
        for bar, val in zip(bars, vals):
            ax.text(val + max_val * 0.012,
                    bar.get_y() + bar.get_height() / 2,
                    f"{val:.1f}%",
                    va="center", ha="left",
                    fontsize=8.5, color=INK, fontweight="bold",
                    fontfamily="DejaVu Sans")

        # Title
        ax.set_title(title, fontsize=13, fontweight="bold",
                     color=INK, pad=16, fontfamily="DejaVu Sans",
                     loc="left")

        # Axes labels
        ax.set_xlabel("Importance (%)", fontsize=9.5, color=INK,
                      labelpad=8, fontfamily="DejaVu Sans")

        # Ticks
        ax.tick_params(axis="both", colors=INK, labelsize=9)
        ax.yaxis.set_tick_params(pad=4)

        # Spines — full box, brand-coloured bottom/left, light on top/right
        for side, lw, col in [("bottom", 1.5, BORDER), ("left", 1.5, BORDER),
                               ("top", 0.8, BORDER), ("right", 0.8, BORDER)]:
            ax.spines[side].set_color(col)
            ax.spines[side].set_linewidth(lw)

        # Grid
        ax.grid(True, axis="x", color=GRID, linewidth=0.7, linestyle="--", alpha=0.8)
        ax.set_axisbelow(True)
        ax.set_xlim(0, max_val * 1.22)

        # Subtle accent stripe on leftmost spine
        ax.spines["left"].set_color("#6C5CE7")
        ax.spines["left"].set_linewidth(3)

        fig.tight_layout(pad=1.4)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight",
                    facecolor="white", dpi=150)
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        try:
            plt.close(fig)
        except Exception:
            pass
        return None


def render_ml_comparison(leaderboard: list, metric_label: str = "Score",
                         best_model: str = "", is_clf: bool = False) -> "bytes | None":
    """Polished horizontal bar chart for model comparison.

    Returns PNG bytes, or None if matplotlib is unavailable.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Patch
        import numpy as np
    except Exception:
        return None

    try:
        models = [r["model"] for r in leaderboard]
        raw_scores = [r["score"] for r in leaderboard]
        stds = [r.get("std", 0.0) for r in leaderboard]
        scores = [s * 100 if is_clf else s for s in raw_scores]
        stds_d = [s * 100 if is_clf else s for s in stds]

        # Sort ascending so best is at top
        order = sorted(range(len(scores)), key=lambda i: scores[i])
        models  = [models[i] for i in order]
        scores  = [scores[i] for i in order]
        stds_d  = [stds_d[i] for i in order]

        BRAND_COL  = "#6C5CE7"
        OTHER_COL  = "#00A8CC"
        bar_colors = [BRAND_COL if m == best_model else OTHER_COL for m in models]

        n = len(models)
        fig_h = max(3.2, n * 0.52 + 1.6)
        fig, ax = plt.subplots(figsize=(9.4, fig_h), dpi=150)
        fig.patch.set_facecolor("white")
        ax.set_facecolor("#FAFAFA")

        has_err = any(s > 0 for s in stds_d)
        bars = ax.barh(models, scores,
                       color=bar_colors, height=0.58,
                       edgecolor="white", linewidth=0.8,
                       xerr=stds_d if has_err else None,
                       error_kw=dict(color="#555555", capsize=4,
                                     linewidth=1.1, capthick=1.1))

        max_s = float(max(scores)) if scores else 1.0
        for bar, val in zip(bars, scores):
            lbl = f"{val:.1f}%" if is_clf else f"{val:.3f}"
            ax.text(val + max_s * 0.012,
                    bar.get_y() + bar.get_height() / 2,
                    lbl, va="center", ha="left",
                    fontsize=8.5, color=INK, fontweight="bold",
                    fontfamily="DejaVu Sans")

        ax.set_title(f"Model Comparison — {metric_label}",
                     fontsize=13, fontweight="bold",
                     color=INK, pad=16, loc="left",
                     fontfamily="DejaVu Sans")
        x_lbl = f"{metric_label} (%)" if is_clf else metric_label
        ax.set_xlabel(x_lbl, fontsize=9.5, color=INK,
                      labelpad=8, fontfamily="DejaVu Sans")

        ax.tick_params(axis="both", colors=INK, labelsize=9)
        ax.yaxis.set_tick_params(pad=4)

        for side, lw, col in [("bottom", 1.5, BORDER), ("left", 1.5, BORDER),
                               ("top", 0.8, BORDER), ("right", 0.8, BORDER)]:
            ax.spines[side].set_color(col)
            ax.spines[side].set_linewidth(lw)
        ax.spines["left"].set_color(BRAND_COL)
        ax.spines["left"].set_linewidth(3)

        ax.grid(True, axis="x", color=GRID, linewidth=0.7, linestyle="--", alpha=0.8)
        ax.set_axisbelow(True)
        ax.set_xlim(0, max_s * 1.22)

        legend_els = [
            Patch(facecolor=BRAND_COL, edgecolor="white", label=f"Winner: {best_model}"),
            Patch(facecolor=OTHER_COL, edgecolor="white", label="Other models"),
        ]
        ax.legend(handles=legend_els, loc="lower right",
                  frameon=True, framealpha=0.92,
                  fontsize=8.5, edgecolor=BORDER,
                  fancybox=True)

        fig.tight_layout(pad=1.4)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight",
                    facecolor="white", dpi=150)
        plt.close(fig)
        return buf.getvalue()
    except Exception:
        try:
            plt.close(fig)
        except Exception:
            pass
        return None
