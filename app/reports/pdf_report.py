"""Professional branded PDF report via ReportLab."""
from __future__ import annotations

import io
from datetime import datetime

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
    HRFlowable, KeepTogether, Image,
)

BRAND = colors.HexColor("#6C5CE7")
BRAND2 = colors.HexColor("#00A8CC")
DARK = colors.HexColor("#1A1A2E")
GREY = colors.HexColor("#6B7280")
LIGHT = colors.HexColor("#F4F4FB")
GOOD = colors.HexColor("#16A34A")
WARN = colors.HexColor("#D97706")
CRIT = colors.HexColor("#DC2626")
PAGE_W = A4[0]


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("DICover", parent=ss["Title"], fontSize=40,
                          textColor=BRAND, spaceAfter=2, alignment=TA_CENTER,
                          leading=46, fontName="Helvetica-Bold"))
    ss.add(ParagraphStyle("DICoverSub", parent=ss["Normal"], fontSize=14,
                          textColor=DARK, alignment=TA_CENTER, spaceAfter=6,
                          leading=20))
    ss.add(ParagraphStyle("DICoverMeta", parent=ss["Normal"], fontSize=10,
                          textColor=GREY, alignment=TA_CENTER, leading=16))
    ss.add(ParagraphStyle("DIH2", parent=ss["Heading2"], fontSize=16,
                          textColor=DARK, spaceBefore=6, spaceAfter=4,
                          fontName="Helvetica-Bold"))
    ss.add(ParagraphStyle("DIBodyText", parent=ss["Normal"], fontSize=10.5,
                          textColor=colors.HexColor("#333333"), leading=16,
                          alignment=TA_JUSTIFY, spaceAfter=6))
    ss.add(ParagraphStyle("DIBulletItem", parent=ss["Normal"], fontSize=10.5,
                          leftIndent=14, leading=16, spaceAfter=5,
                          textColor=colors.HexColor("#333333")))
    ss.add(ParagraphStyle("DICaption", parent=ss["Normal"], fontSize=9,
                          textColor=GREY, leading=13, spaceAfter=8))
    return ss


def _section(title, ss):
    """A heading with an accent underline rule, kept together."""
    return [
        Spacer(1, 6),
        Paragraph(title, ss["DIH2"]),
        HRFlowable(width="100%", thickness=2, color=BRAND,
                   spaceBefore=2, spaceAfter=10, lineCap="round"),
    ]


def _data_table(data, col_widths=None, highlight_sev_col=None):
    # Each cell is wrapped in a Paragraph so long text WRAPS within the column
    # instead of spilling outside the table.
    hdr = ParagraphStyle("cellHdr", fontName="Helvetica-Bold", fontSize=9.5,
                         textColor=colors.white, leading=12, alignment=TA_LEFT)
    body = ParagraphStyle("cellBody", fontName="Helvetica", fontSize=9,
                          textColor=colors.HexColor("#333333"), leading=12,
                          alignment=TA_LEFT)

    def esc(v):
        return (str("" if v is None else v)
                .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    wrapped = []
    for ri, row in enumerate(data):
        wrow = []
        for ci, val in enumerate(row):
            if ri == 0:
                wrow.append(Paragraph(esc(val), hdr))
            elif highlight_sev_col is not None and ci == highlight_sev_col:
                c = GOOD if val == "Good" else WARN if val == "Warning" else CRIT
                sev = ParagraphStyle(f"sev{ri}", parent=body, textColor=c,
                                     fontName="Helvetica-Bold")
                wrow.append(Paragraph(esc(val), sev))
            else:
                wrow.append(Paragraph(esc(val), body))
        wrapped.append(wrow)

    t = Table(wrapped, hAlign="LEFT", colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D7D7E5")),
        ("BOX", (0, 0), (-1, -1), 1.2, BRAND),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("BACKGROUND", (0, 0), (-1, 0), BRAND),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def _kpi_strip(report):
    """A row of KPI boxes for the cover page.

    Each KPI is a single cell with the value and label stacked vertically, so
    there is no horizontal grid line cutting across the numbers. Only thin
    vertical separators divide the five boxes.
    """
    score = report["health"]["score"]
    cells = [
        (f"{score}", "Health Score"),
        (f"{report['rows']:,}", "Records"),
        (f"{report['cols']}", "Columns"),
        (f"{report['missing_total']:,}", "Missing"),
        (f"{report['duplicates']:,}", "Duplicates"),
    ]
    col = (PAGE_W - 4 * cm) / 5
    row = [[Paragraph(f"<b>{val}</b>", _big()), Spacer(1, 9),
            Paragraph(lbl.upper(), _small())] for val, lbl in cells]
    t = Table([row], colWidths=[col] * 5)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 1, BRAND),
        ("LINEAFTER", (0, 0), (-2, -1), 0.5, colors.HexColor("#D7D7E5")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 16),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 16),
    ]))
    return t


def _big():
    return ParagraphStyle("big", fontSize=20, textColor=BRAND,
                          alignment=TA_CENTER, fontName="Helvetica-Bold")


def _small():
    return ParagraphStyle("small", fontSize=8.5, textColor=DARK,
                          alignment=TA_CENTER, fontName="Helvetica-Bold",
                          leading=11)


def _header_footer(canvas, doc):
    canvas.saveState()
    # top accent band on content pages (not cover, page>1)
    if doc.page > 1:
        canvas.setFillColor(BRAND)
        canvas.rect(0, A4[1] - 14, PAGE_W, 14, fill=1, stroke=0)
        canvas.setFillColor(GREY)
        canvas.setFont("Helvetica", 8)
        canvas.drawString(2 * cm, 1.1 * cm, "DataInsight Studio  ·  Data Intelligence Report")
        canvas.drawRightString(PAGE_W - 2 * cm, 1.1 * cm, f"Page {doc.page}")
        canvas.setStrokeColor(colors.HexColor("#E0E0EC"))
        canvas.line(2 * cm, 1.5 * cm, PAGE_W - 2 * cm, 1.5 * cm)
    canvas.restoreState()


def build_pdf(df: pd.DataFrame, report: dict, stats: pd.DataFrame,
              ins: dict, story: dict | None = None,
              chart_items: list | None = None,
              ai_stats: str | None = None,
              ml: dict | None = None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=2 * cm,
                            bottomMargin=2 * cm, leftMargin=2 * cm,
                            rightMargin=2 * cm, title="DataInsight Report")
    ss = _styles()
    e = []

    # ---------------- COVER ----------------
    e.append(Spacer(1, 3.4 * cm))
    e.append(Paragraph(
        "<font color='#00A8CC'>—</font> &nbsp; ANALYTICS &nbsp; <font color='#00A8CC'>—</font>",
        ParagraphStyle("logo", fontSize=11, alignment=TA_CENTER,
                       textColor=GREY, spaceAfter=10)))
    e.append(Paragraph("DataInsight Studio", ss["DICover"]))
    e.append(Spacer(1, 0.5 * cm))           # <-- generous gap so title never overlaps
    e.append(HRFlowable(width="40%", thickness=2, color=BRAND2,
                        spaceBefore=2, spaceAfter=14, hAlign="CENTER"))
    e.append(Paragraph("Data Intelligence Report", ss["DICoverSub"]))
    e.append(Spacer(1, 0.3 * cm))
    e.append(Paragraph(datetime.now().strftime("Generated %d %B %Y at %H:%M"),
                       ss["DICoverMeta"]))
    e.append(Spacer(1, 1.4 * cm))
    e.append(_kpi_strip(report))
    e.append(Spacer(1, 1.4 * cm))
    e.append(Paragraph(
        "This report was generated entirely offline by DataInsight Studio. "
        "It summarizes data quality, descriptive statistics, and automated "
        "business insights for the supplied dataset.", ss["DICaption"]))
    e.append(PageBreak())

    # ---------------- EXECUTIVE SUMMARY ----------------
    e += _section("1. Executive Summary", ss)
    e.append(Paragraph(ins["executive_summary"], ss["DIBodyText"]))
    e.append(Spacer(1, 6))
    e.append(Paragraph(
        f"The dataset comprises <b>{report['rows']:,} records</b> across "
        f"<b>{report['cols']} columns</b>. A total of "
        f"<b>{report['missing_total']:,} missing values</b> and "
        f"<b>{report['duplicates']:,} duplicate rows</b> were identified, "
        f"yielding an overall data-health score of "
        f"<b>{report['health']['score']}/100</b>.", ss["DIBodyText"]))

    # ---------------- ABOUT THIS DATASET (deep narrative) ----------------
    e += _section("2. About This Dataset", ss)
    if story:
        e.append(Paragraph("<b>What this report is about.</b> " + story["about"],
                           ss["DIBodyText"]))
        e.append(Paragraph("<b>What the dataset consists of.</b> "
                           + story["composition"], ss["DIBodyText"]))
        e.append(Paragraph("<b>Data completeness.</b> " + story["completeness"],
                           ss["DIBodyText"]))
        e.append(Spacer(1, 4))

    overview = [["Property", "Value"]]
    overview += [
        ["Total Records", f"{report['rows']:,}"],
        ["Total Columns", f"{report['cols']}"],
        ["Numeric Columns", f"{df.select_dtypes('number').shape[1]}"],
        ["Text / Category Columns", f"{df.select_dtypes(exclude='number').shape[1]}"],
        ["Total Data Cells", f"{df.size:,}"],
        ["Memory Footprint", f"{df.memory_usage(deep=True).sum()/1024:.1f} KB"],
    ]
    e.append(_data_table(overview, col_widths=[7 * cm, 7 * cm]))

    # ---- column-by-column dictionary ----
    if story and story.get("columns"):
        e.append(Spacer(1, 10))
        e.append(Paragraph("<b>Column dictionary.</b> Each field, its type, and "
                           "what it contains:", ss["DIBodyText"]))
        cd = [["Column", "Type", "Description"]]
        cd += [[c[0], c[1].title(), c[2]] for c in story["columns"][:30]]
        e.append(_data_table(cd, col_widths=[4.5 * cm, 2.5 * cm, 7 * cm]))
        if len(story["columns"]) > 30:
            e.append(Paragraph(f"… and {len(story['columns']) - 30} more columns.",
                               ss["DICaption"]))

    # ---------------- DATA QUALITY ----------------
    e += _section("3. Data Quality Assessment", ss)
    e.append(Paragraph(
        "Each quality dimension is scored by prevalence and assigned a severity "
        "rating. <font color='#16A34A'><b>Good</b></font> indicates minimal impact, "
        "<font color='#D97706'><b>Warning</b></font> a moderate issue, and "
        "<font color='#DC2626'><b>Critical</b></font> a problem requiring attention.",
        ss["DIBodyText"]))
    q = [["Issue", "Count", "Percentage", "Severity"]]
    for it in report["health"]["issues"]:
        q.append([it["issue"], f"{it['count']:,}", f"{it['pct']}%", it["severity"]])
    e.append(_data_table(q, col_widths=[6 * cm, 3 * cm, 3.5 * cm, 3.5 * cm],
                         highlight_sev_col=3))

    # ---------------- STATISTICS ----------------
    e.append(PageBreak())
    e += _section("4. Statistical Analysis", ss)
    if not stats.empty:
        e.append(Paragraph(
            "Descriptive statistics for each numeric column. A large gap between "
            "the mean and median often signals the presence of outliers.",
            ss["DIBodyText"]))
        cols = ["column", "mean", "median", "std", "min", "max"]
        sd = [["Column", "Mean", "Median", "Std Dev", "Min", "Max"]]
        for _, r in stats.head(15).iterrows():
            sd.append([str(r["column"])] +
                      [f"{r[c]:,.2f}" if isinstance(r[c], (int, float)) else str(r[c])
                       for c in cols[1:]])
        e.append(_data_table(
            sd, col_widths=[3.7 * cm] + [2.66 * cm] * 5))
        if ai_stats:
            e.append(Spacer(1, 8))
            e.append(Paragraph("<b>What these statistics mean.</b> " + ai_stats,
                               ss["DIBodyText"]))
    else:
        e.append(Paragraph("No numeric columns available for statistical analysis.",
                           ss["DIBodyText"]))

    # ---------------- VISUAL ANALYSIS (user-added charts) ----------------
    if chart_items:
        e.append(PageBreak())
        e += _section("5. Visual Analysis", ss)
        e.append(Paragraph(
            "The charts below were selected in Chart Studio. Each is accompanied "
            "by an automatically generated interpretation of what it shows.",
            ss["DIBodyText"]))
        img_w = PAGE_W - 4 * cm   # fit within margins
        fig_cap = ParagraphStyle("DIFigCap", parent=ss["DIBodyText"],
                                 alignment=TA_CENTER, fontName="Helvetica-Bold",
                                 fontSize=10.5, textColor=DARK,
                                 spaceBefore=6, spaceAfter=4)
        for i, item in enumerate(chart_items, 1):
            block = []
            png = item.get("png")
            if png:
                aspect = item.get("aspect", 0.56)
                img = Image(io.BytesIO(png), width=img_w, height=img_w * aspect)
                img.hAlign = "CENTER"
                block.append(img)
            # caption goes BELOW the image, centred
            block.append(Paragraph(f"Figure {i}. {item.get('title', 'Chart')}",
                                   fig_cap))
            block.append(Spacer(1, 4))
            block.append(Paragraph(item.get("narrative", ""), ss["DIBodyText"]))
            block.append(Spacer(1, 12))
            e.append(KeepTogether(block))

    # ---------------- MACHINE LEARNING ----------------
    if ml:
        e.append(PageBreak())
        e += _section("6. Machine Learning", ss)
        is_clf = ml.get("metric") == "accuracy"

        # ── 6a Overview ──────────────────────────────────────────────────────
        e.append(Paragraph(
            f"A <b>{ml.get('task')}</b> model was trained to predict "
            f"<b>{ml.get('target')}</b>. The best-performing model was "
            f"<b>{ml.get('best')}</b>, scoring {ml.get('metric_label')} = "
            f"<b>{ml.get('score')}</b>.", ss["DIBodyText"]))

        # ── 6b Model Comparison ───────────────────────────────────────────────
        comp_png = ml.get("comp_png")
        if comp_png:
            e.append(Spacer(1, 8))
            e.append(Paragraph("<b>Model Comparison</b>", ss["DIBodyText"]))
            img_w = PAGE_W - 4 * cm
            comp_img = Image(io.BytesIO(comp_png), width=img_w,
                             height=img_w * ml.get("comp_aspect", 0.55))
            comp_img.hAlign = "CENTER"
            e.append(comp_img)
            e.append(Paragraph(
                f"Figure: All candidate models compared by {ml.get('metric_label')}. "
                f"<font color='#6C5CE7'><b>{ml.get('best')}</b></font> (purple) "
                f"was selected as the winner. Error bars show cross-validation "
                f"variance — smaller bars indicate more consistent performance.",
                ss["DICaption"]))
        else:
            # Fallback: plain leaderboard table
            lb = [["Model", ml.get("metric_label", "Score")]]
            for r in ml.get("leaderboard", []):
                sc = (f"{r['score']*100:.1f}%" if is_clf else f"{r['score']:.3f}")
                lb.append([r["model"], sc])
            e.append(_data_table(lb, col_widths=[9 * cm, 5 * cm]))

        # ── 6c Most Influential Features ──────────────────────────────────────
        png = ml.get("png")
        if png:
            e.append(Spacer(1, 14))
            e.append(Paragraph("<b>Most Influential Features</b>", ss["DIBodyText"]))
            img_w = PAGE_W - 4 * cm
            fi_img = Image(io.BytesIO(png), width=img_w,
                           height=img_w * ml.get("aspect", 0.6))
            fi_img.hAlign = "CENTER"
            e.append(fi_img)
            fi_summary = ml.get("fi_summary", "")
            if fi_summary:
                e.append(Paragraph(fi_summary, ss["DICaption"]))

        # ── 6d Narrative ──────────────────────────────────────────────────────
        if ml.get("narrative"):
            e.append(Spacer(1, 10))
            e.append(Paragraph(ml["narrative"], ss["DIBodyText"]))

    # ---------------- INSIGHTS ----------------
    e.append(PageBreak())
    e += _section("7. Key Findings & Recommendations", ss)
    blocks = [
        ("Key Findings", "key_findings", "#6C5CE7"),
        ("Business Opportunities", "opportunities", "#16A34A"),
        ("Data Risks", "risks", "#DC2626"),
        ("Recommendations", "recommendations", "#00A8CC"),
    ]
    for title, key, hexc in blocks:
        items = ins.get(key, [])
        sub = [Paragraph(f"<font color='{hexc}'><b>{title}</b></font>", ss["DIBodyText"])]
        for item in items:
            sub.append(Paragraph(f"•&nbsp;&nbsp;{item}", ss["DIBulletItem"]))
        sub.append(Spacer(1, 6))
        e.append(KeepTogether(sub))

    doc.build(e, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return buf.getvalue()
