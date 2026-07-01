# DataInsight Studio

> Transform Raw Data Into Actionable Intelligence

A premium, **fully offline** desktop analytics platform for CSV/XLSX data.
No internet, no APIs, no subscriptions, no cloud — all processing happens
locally on your machine.

---

## Features

| Area | Capabilities |
|------|--------------|
| **Data Quality** | Missing values, duplicates, outliers (IQR), type issues, inconsistent categories, empty strings, invalid email formats |
| **Health Score** | 0–100 dataset health score with severity-tagged issue breakdown + gauge |
| **Cleaning Center** | One-click trim/impute/de-dupe/normalise/outlier-cap with before→after metrics |
| **EDA** | Mean, median, mode, variance, std, skewness, kurtosis; correlation heatmap; distributions; category & time-series analysis |
| **Insight Engine** | Rule-based business insights (no AI APIs): executive summary, key findings, opportunities, risks, recommendations |
| **Interactive Dashboard** | Bar, line, scatter, pie, treemap, boxplot, heatmap — all interactive, zoomable, animated |
| **Reports** | Branded multi-section PDF (ReportLab) + multi-sheet Excel (OpenPyXL) |
| **Export** | CSV, JSON, Excel, PDF |
| **UX** | Glassmorphism, dark/light themes, entrance/hover/stagger animations, animated processing tracker |

---

## Project Structure

```
datainsight_studio/
├── launcher.py                 # Desktop entry point (PyInstaller target)
├── DataInsightStudio.spec      # PyInstaller build config
├── requirements.txt
├── README.md
├── .streamlit/config.toml
└── app/
    ├── main.py                 # Streamlit UI / routing
    ├── core/
    │   ├── loader.py           # CSV/XLSX loading + memory downcasting
    │   ├── quality.py          # Quality detection + health score
    │   ├── cleaning.py         # One-click cleaning + metrics
    │   ├── eda.py              # Statistics, correlation, time-series
    │   └── insights.py         # Rule-based insight engine
    ├── ui/
    │   ├── theme.py            # Premium CSS (glassmorphism + animations)
    │   ├── components.py       # KPI cards, gauges, pills, trackers
    │   └── charts.py           # Plotly chart factory
    └── reports/
        ├── pdf_report.py       # Branded PDF
        └── excel_report.py     # Multi-sheet Excel
```

---

## Run from source

```bash
pip install -r requirements.txt
streamlit run app/main.py
```

Open http://localhost:8501.

---

## Build the standalone Windows executable

On a **Windows** machine (PyInstaller produces OS-native binaries):

```bash
pip install -r requirements.txt
pyinstaller DataInsightStudio.spec
```

The bundled app appears in `dist/DataInsightStudio/`. Run
`dist/DataInsightStudio/DataInsightStudio.exe` — it starts a local
server and opens your browser automatically. The whole folder is portable
and runs without internet.

> Tip: zip `dist/DataInsightStudio/` to distribute. For a single-file build,
> change `exclude_binaries=True` to `False` and drop the `COLLECT` step in the
> spec, but the one-folder build starts faster.

---

## Performance

- `@st.cache_data` caches analysis so re-navigation is instant.
- Datasets > 50k rows are automatically memory-downcast.
- IQR/correlation use vectorised pandas/numpy — handles 100k+ rows smoothly.

---

## Logging

Runtime logs are written to `datainsight.log` in the working directory and
mirrored to the console.

---

## Notes

- All analytics are deterministic statistical methods; the "insight engine"
  uses rule thresholds, **not** any external AI service.
- Email-format validation only triggers on columns whose name contains
  "email"/"mail".
