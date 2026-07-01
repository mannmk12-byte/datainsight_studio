# DataInsight Studio — How to Use

A simple, friendly guide to using the app. No experience needed.

DataInsight Studio is a **100% offline** data analysis tool. You give it a
spreadsheet, it cleans it, shows you charts and insights, and writes you a
polished report. Your data never leaves your computer.

---

## 1. Open the app

- If you installed it: open **DataInsight Studio** from the Start menu or
  desktop shortcut.
- A splash screen appears, then the app opens in its own window. The first
  launch is a little slow — give it a few seconds.

---

## 2. Upload your data

On the home screen, drag a **CSV or Excel** file onto the upload box (or click to
browse). Supported: `.csv`, `.xlsx`, `.xls`.

As soon as it loads, you land on the **Dashboard**.

---

## 3. The workflow (left sidebar menu)

The app is designed to be used top-to-bottom:

> **Dashboard → Cleaning → EDA → Charts → Pivot → Forecast → Insights → Export**

When you first upload, only the **Dashboard** and **Cleaning** are open. The rest
unlocks after you clean your data — this keeps every chart and insight accurate.

### Dashboard
Your first look at the **original** data: total rows/columns, missing values,
duplicates, outliers, a health score, and a data preview. This shows you what
needs fixing.

### Cleaning  *(the key step — unlocks everything else)*
The **Clean & Prepare** page. Work through the sections:

1. **Columns** — untick any columns you don't want to keep.
2. **Filter rows** *(optional)* — keep only rows that match a condition, e.g.
   `Sales > 100` or `Region contains west`.
3. **Cleaning options** — tick the fixes you want (trim spaces, fix numbers
   stored as text, standardise categories, drop duplicates, cap outliers) and
   choose how to handle missing numbers/text.

Click **✅ Apply & prepare data**. You'll see a **before → after** comparison
(health score, rows, columns, missing cells) and the rest of the menu unlocks.
Everything from here on uses your **cleaned** data.

### EDA (Exploratory Data Analysis)
Statistical summary of each numeric column (average, spread, skew, etc.), a
correlation heatmap, distributions, and category breakdowns. If the optional AI
is on, click **🔍 Explain these statistics** for a plain-English explanation.

### Charts (Chart Studio)
Build any chart and customise it fully:
- Pick a **chart type** (Bar, Line, Scatter, Pie, Treemap, Boxplot, Histogram,
  Heatmap).
- Choose **any column** for the X and Y axes, set the aggregation, sort, top-N,
  colours, height, and more.
- Hover a chart for exact values; drag to zoom.

**Add a chart to your report:** click **➕ Add this chart to the report**. It's
saved with a written explanation. Add as many as you like — they appear in a
"📋 In your report" list (remove any with the ✕). These all go into the PDF.

### Pivot
Summarise data like a spreadsheet pivot table: pick rows to **group by**, an
optional column split, a numeric **measure**, and an **aggregation** (sum, mean,
count, etc.). Download the result as CSV.

### Forecast
Project a numeric measure into the future. Pick a **date column**, a **measure**,
the period (daily→yearly) and how many periods ahead. You get a chart with a
trend line and a confidence band, plus a **back-test accuracy** score that tells
you how much to trust it.

### Insights
An automatic executive summary plus key findings, opportunities, risks, and
recommendations. With AI on, generate a more detailed version.

### Export
Build and download your outputs:
1. Type a **file name** for your downloads.
2. Download the data as **CSV / JSON**, or build a **PDF** or **Excel** report.
3. The **PDF report** includes: an executive summary, an "About this dataset"
   section, the statistics, your added charts with explanations, and key
   findings.

---

## 4. Optional: turn on AI (local & free)

The app can use a free, local AI (via **Ollama**) to write more detailed reports,
chart stories, and statistics explanations. It runs on your own PC — still
offline, no account, no key.

1. Install **Ollama** from **ollama.com**.
2. Open a terminal and run: `ollama pull gemma4:e2b`  (Google Gemma 4)
3. In the app sidebar, open **🤖 AI Assist**, pick the model, and click
   **Test connection** — a green light means it's ready.

Ollama automatically runs the model on your **NVIDIA GPU** if its drivers are
installed (it never uses an Intel integrated GPU). On laptops with both, see the
GPU note below.

When the green light is on, AI buttons appear on the EDA, Chart Studio, Insights,
Forecast, and Export pages. Without it, the app uses its built-in writing — so
nothing ever breaks.

---

## 5. Good to know

- **Everything is offline and private.** Your data stays on your computer. (The
  only exception is if you choose to use AI — that runs locally too via Ollama.)
- **Load a different file** anytime with **🔄 Load new dataset** in the sidebar.
- **Reports**: download buttons save to your browser/PC's Downloads folder unless
  you've set it to ask where to save.
- **Cleaned vs. original**: the Dashboard shows original data before cleaning and
  cleaned data after; the Cleaning page always shows the before/after comparison.

---

## 6. Quick troubleshooting

- **A section is locked** → you haven't cleaned the data yet. Go to **Cleaning**
  and click **Apply & prepare data**.
- **"Can't reach this page" on launch** → the local engine was still starting.
  Wait ~30 seconds and reload, or close and reopen the app. (It's not an internet
  problem — the app runs on your own PC.)
- **AI buttons don't appear** → Ollama isn't running. Open it, confirm the green
  light in the sidebar AI panel.
- **The app feels slow** → the first launch and first chart are the slowest; it
  speeds up after that.

---

*DataInsight Studio · Offline analytics · By Mxnnzhere*
