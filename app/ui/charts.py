"""Plotly chart factory with consistent premium theme + load animations."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Vibrant, harmonious categorical palette.
SEQ = ["#6366F1", "#06B6D4", "#10B981", "#F59E0B", "#EF4444",
       "#EC4899", "#8B5CF6", "#14B8A6", "#F97316", "#3B82F6"]

# Smooth gradient used to colour single-series bars / histograms by value
# (taller = deeper) — gives a premium look instead of flat blue.
GRAD = [[0.0, "#22D3EE"], [0.5, "#6366F1"], [1.0, "#7C3AED"]]


def _style(fig, height=460, dark=True):
    # Theme-aware colors. A SOLID paper/plot background is used (not transparent)
    # so axis tick labels — which render in the chart margins — always contrast
    # with their background, including in Streamlit's fullscreen modal.
    if dark:
        paper = plot = "#0B0B0F"
        text = "#EDEDF5"
        grid = "rgba(255,255,255,0.08)"
        axis_line = "rgba(255,255,255,0.28)"
        legend_bg = "rgba(20,20,26,0.85)"
        legend_border = "rgba(255,255,255,0.12)"
    else:
        paper = plot = "#FFFFFF"
        text = "#1A1A2E"
        grid = "rgba(0,0,0,0.08)"
        axis_line = "rgba(0,0,0,0.30)"
        legend_bg = "rgba(255,255,255,0.7)"
        legend_border = "#E5E7EB"

    fig.update_layout(
        height=height,
        # generous top margin keeps the centered title clear of the plot;
        # right margin reserves room for a vertical legend so it never
        # overlaps the title or the chart.
        margin=dict(l=70, r=40, t=80, b=90),
        paper_bgcolor=paper,
        plot_bgcolor=plot,
        font=dict(family="Inter, sans-serif", color=text, size=13),
        colorway=SEQ,
        title=dict(font=dict(family="Sora, sans-serif", size=18, color=text),
                   x=0.5, xanchor="center", y=0.97, yanchor="top"),
        # horizontal legend centered BELOW the plot: never overlaps the title
        # and never gets clipped off the right edge of the chart.
        legend=dict(bgcolor=legend_bg, bordercolor=legend_border,
                    borderwidth=1, orientation="h",
                    yanchor="top", y=-0.18, xanchor="center", x=0.5,
                    font=dict(color=text), title_font=dict(color=text)),
        hoverlabel=dict(
            bgcolor=("rgba(17,17,24,0.96)" if dark else "rgba(255,255,255,0.98)"),
            bordercolor=("rgba(255,255,255,0.14)" if dark else "#E5E7EB"),
            font=dict(size=13, family="Inter, sans-serif",
                      color=("#EDEDF5" if dark else "#1A1A2E")),
            align="left", namelength=-1),
        hovermode="closest",
        bargap=0.28,
    )
    # mirror=True draws axis lines on all four sides -> a clean box border.
    fig.update_xaxes(gridcolor=grid, zeroline=False, showline=True,
                     linecolor=axis_line, linewidth=1, mirror=True,
                     ticks="outside", tickfont=dict(size=12, color=text),
                     automargin=True, title_font=dict(color=text))
    fig.update_yaxes(gridcolor=grid, zeroline=False, showline=True,
                     linecolor=axis_line, linewidth=1, mirror=True,
                     ticks="outside", tickfont=dict(size=12, color=text),
                     automargin=True, title_font=dict(color=text))
    return fig


def gauge(score: float, dark=True):
    color = "#22C55E" if score >= 75 else "#F59E0B" if score >= 50 else "#EF4444"
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": "/100", "font": {"size": 38, "color": color}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1,
                     "tickcolor": "#888"},
            "bar": {"color": color, "thickness": 0.30},
            "bgcolor": "rgba(0,0,0,0)",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 50], "color": "rgba(239,68,68,0.18)"},
                {"range": [50, 75], "color": "rgba(245,158,11,0.18)"},
                {"range": [75, 100], "color": "rgba(34,197,94,0.18)"},
            ],
            "threshold": {"line": {"color": color, "width": 4},
                          "thickness": 0.75, "value": score},
        },
    ))
    return _style(fig, 320, dark)


def bar(df, x, y, dark=True, title="", color=None, height=460, orientation="v"):
    """Single or grouped bar chart. `y` may be a list for multi-compare."""
    if orientation == "h":
        fig = px.bar(df, x=y, y=x, title=title, color=color, barmode="group",
                     text_auto=".2s", orientation="h")
    else:
        fig = px.bar(df, x=x, y=y, title=title, color=color, barmode="group",
                     text_auto=".2s")
    fig.update_traces(marker_line_width=0, marker_cornerradius=7,
                      textposition="outside", textfont_size=11,
                      textfont_family="Inter, sans-serif", cliponaxis=False)
    # Single-series bars get a value-based gradient instead of flat blue.
    if isinstance(y, str) and color is None:
        vals = df[y]
        fig.update_traces(marker=dict(color=vals, colorscale=GRAD, showscale=False,
                                      line=dict(width=0), cornerradius=7))
    return _style(fig, height=height, dark=dark)


def line(df, x, y, dark=True, title="", height=460):
    """Line chart; `y` may be a list to plot several series at once."""
    fig = px.line(df, x=x, y=y, title=title, markers=True)
    fig.update_traces(line=dict(width=3, shape="spline", smoothing=0.6),
                      marker=dict(size=7, line=dict(width=1.5, color="white")))
    return _style(fig, height=height, dark=dark)


def forecast_chart(data, date_col, value_col, dark=True, title="", height=480):
    """Actual line + dashed forecast line + shaded confidence band."""
    act = data[data["kind"] == "Actual"]
    fc = data[data["kind"] == "Forecast"]
    fig = go.Figure()
    if fc["upper"].notna().any():
        band_x = list(fc[date_col]) + list(fc[date_col][::-1])
        band_y = list(fc["upper"]) + list(fc["lower"][::-1])
        fig.add_trace(go.Scatter(x=band_x, y=band_y, fill="toself",
                                 fillcolor="rgba(245,158,11,0.15)",
                                 line=dict(width=0), hoverinfo="skip",
                                 name="95% range"))
    fig.add_trace(go.Scatter(x=act[date_col], y=act[value_col],
                             mode="lines+markers", name="Actual",
                             line=dict(color="#0EA5E9", width=3)))
    connect = pd.concat([act.tail(1), fc]) if len(act) and len(fc) else fc
    fig.add_trace(go.Scatter(x=connect[date_col], y=connect[value_col],
                             mode="lines+markers", name="Forecast",
                             line=dict(color="#F59E0B", width=3, dash="dash")))
    fig.update_layout(title=title)
    return _style(fig, height=height, dark=dark)


def scatter(df, x, y, color=None, size=None, dark=True, title="", height=460, trendline=False):
    plot_df = df
    # `size` must be numeric for Plotly; coerce a non-numeric pick (and drop
    # NaN/negative sizes) so any column can be chosen without crashing.
    if size is not None and not pd.api.types.is_numeric_dtype(df[size]):
        plot_df = df.copy()
        plot_df[size] = pd.to_numeric(plot_df[size], errors="coerce")
        plot_df = plot_df[plot_df[size] > 0]
    kwargs = dict(x=x, y=y, color=color, size=size, title=title,
                  opacity=0.8, size_max=22)
    if trendline:
        try:
            import statsmodels  # noqa
            kwargs["trendline"] = "ols"
        except Exception:
            pass
    fig = px.scatter(plot_df, **kwargs)
    fig.update_traces(marker=dict(line=dict(width=1, color="white"),
                                  opacity=0.82))
    return _style(fig, height=height, dark=dark)


def heatmap(corr: pd.DataFrame, dark=True, title="Correlation Matrix"):
    fig = go.Figure(go.Heatmap(
        z=corr.values, x=corr.columns, y=corr.columns,
        colorscale=[[0, "#EF4444"], [0.5, "#FFFFFF"], [1, "#6366F1"]],
        zmid=0, text=np.round(corr.values, 2), texttemplate="%{text}",
        textfont={"size": 11, "color": "#1A1A2E"},
        colorbar=dict(thickness=14, len=0.8),
        hovertemplate="%{x} ↔ %{y}<br>r = %{z:.2f}<extra></extra>",
    ))
    fig.update_layout(title=title)
    return _style(fig, 480, dark)


def histogram(df, col, dark=True):
    # Works for ANY column: numeric → binned distribution with a box marginal;
    # categorical/text → a frequency count of each value (no box marginal, which
    # only makes sense for numeric data).
    is_num = pd.api.types.is_numeric_dtype(df[col])
    fig = px.histogram(df, x=col,
                       nbins=40 if is_num else None,
                       title=f"Distribution — {col}",
                       marginal="box" if is_num else None,
                       color_discrete_sequence=["#6366F1"])
    # style only the histogram bars (not the box marginal, whose marker has no
    # cornerradius property)
    fig.update_traces(selector=dict(type="histogram"),
                      marker=dict(line=dict(width=1, color="white"),
                                  cornerradius=4, opacity=0.9))
    return _style(fig, 480, dark)


def box(df, cols, dark=True, title=""):
    """Boxplot; `cols` may be a list to compare several columns side by side.

    Any selected column is coerced to numeric (non-numbers become NaN and are
    dropped) so non-numeric columns can be chosen without crashing the chart.
    """
    if isinstance(cols, str):
        cols = [cols]
    work = df[cols].apply(pd.to_numeric, errors="coerce")
    melted = work.melt(var_name="Column", value_name="Value").dropna(subset=["Value"])
    fig = px.box(melted, x="Column", y="Value", color="Column",
                 title=title or f"Boxplot — {', '.join(cols)}", points="outliers")
    return _style(fig, dark=dark)


def pie(series: pd.Series, dark=True, title=""):
    fig = px.pie(values=series.values, names=series.index, title=title, hole=0.58,
                 color_discrete_sequence=SEQ)
    n = len(series)
    pulls = [0.06 if i == 0 else 0 for i in range(n)]  # pop the largest slice
    fig.update_traces(textposition="outside", textinfo="percent+label",
                      pull=pulls, rotation=20,
                      marker=dict(line=dict(color=("#0B0B0F" if dark else "white"),
                                            width=2)))
    return _style(fig, dark=dark)


def treemap(series: pd.Series, dark=True, title=""):
    fig = px.treemap(names=series.index, parents=[""] * len(series),
                     values=series.values, title=title)
    fig.update_traces(textinfo="label+value+percent root",
                      marker=dict(line=dict(width=1, color="rgba(0,0,0,0.25)")))
    return _style(fig, 480, dark)
