"""Multi-sheet Excel report via OpenPyXL engine through pandas."""
from __future__ import annotations

import io
import pandas as pd


def build_excel(original: pd.DataFrame, cleaned: pd.DataFrame, report: dict,
                stats: pd.DataFrame, ins: dict) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xl:
        original.to_excel(xl, sheet_name="Original Dataset", index=False)
        cleaned.to_excel(xl, sheet_name="Cleaned Dataset", index=False)

        report["missing_table"].to_excel(xl, sheet_name="Missing Values", index=False)

        dup = pd.DataFrame({"Metric": ["Duplicate Rows"], "Value": [report["duplicates"]]})
        dup.to_excel(xl, sheet_name="Duplicates", index=False)

        ot = report["outliers_table"]
        (ot if not ot.empty else pd.DataFrame({"info": ["No outliers detected"]})
         ).to_excel(xl, sheet_name="Outliers", index=False)

        (stats if not stats.empty else pd.DataFrame({"info": ["No numeric columns"]})
         ).to_excel(xl, sheet_name="Statistics", index=False)

        rows = [("Executive Summary", ins["executive_summary"])]
        for label, key in [("Key Finding", "key_findings"),
                           ("Opportunity", "opportunities"),
                           ("Risk", "risks"),
                           ("Recommendation", "recommendations")]:
            for item in ins[key]:
                rows.append((label, item))
        pd.DataFrame(rows, columns=["Type", "Insight"]).to_excel(
            xl, sheet_name="Insights", index=False)

    return buf.getvalue()
