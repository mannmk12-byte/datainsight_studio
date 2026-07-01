# DataInsight Studio 2.0 — Full Rebuild Architecture Plan

Goal: rebuild the front-end as a **React / Next.js + Three.js** immersive app (the
"living digital universe" vision), while **reusing 100% of the Python analytics
you've already built** behind a **FastAPI** backend. Nothing you made is thrown
away — it moves from "Streamlit calls it directly" to "an API serves it."

> Honest note up front: this is an **advanced, multi-session project**. The full
> premium stack (R3F, GSAP, Framer, Lenis, Matter.js, etc.) is real front-end
> engineering. We'll do it in **phases** so you always have something working,
> and I'll scaffold each phase for you. Don't expect it all in one go.

---

## 1. The big picture

```
        ┌─────────────────────────────────────────────────────┐
        │                   DESKTOP APP (Tauri)               │
        │                                                     │
        │   ┌───────────────────────┐   HTTP/JSON + SSE       │
        │   │   FRONTEND (Next.js)   │ ─────────────────────┐  │
        │   │  React + Three.js +    │                      │  │
        │   │  Framer/GSAP/Lenis...  │ ◀──────────────────┐ │  │
        │   └───────────────────────┘                     │ │  │
        │                                                 ▼ │  │
        │   ┌─────────────────────────────────────────────┐ │  │
        │   │   BACKEND (FastAPI, Python)                  │ │  │
        │   │   reuses your existing core/ modules:        │ │  │
        │   │   cleaning · quality · eda · summary ·       │ │  │
        │   │   forecast · automl · insights · reports     │ │  │
        │   └─────────────────────────────────────────────┘ │  │
        │                          │                         │  │
        └──────────────────────────┼─────────────────────────┘  │
                                    ▼                            │
                         Ollama (local AI)  ·  PyTorch (GPU ML) ─┘
```

Two apps that talk over `localhost`:
- **Backend** = your Python brain (analytics, ML, AI), exposed as a JSON API.
- **Frontend** = a beautiful React app that *only* handles UI, motion, and 3D.
- **Tauri** wraps both into one offline desktop program later.

---

## 2. Backend — FastAPI (reuse everything)

Your `app/core/*` and `app/reports/*` modules barely change. We wrap them in API
endpoints. Mapping:

| Existing module | New API endpoint(s) |
|---|---|
| `loader` | `POST /api/dataset` (upload CSV/XLSX) → returns dataset id + preview |
| `quality` | `GET /api/dataset/{id}/quality` (health score, issues) |
| `cleaning` (clean_custom) | `POST /api/dataset/{id}/clean` (options) → cleaned dataset |
| `transform` (filter/pivot/convert) | `POST /api/dataset/{id}/transform`, `/pivot` |
| `eda` | `GET /api/dataset/{id}/eda` (stats, correlation, distributions) |
| `summary` (narrate) | `GET /api/dataset/{id}/summary` |
| `forecast` | `POST /api/dataset/{id}/forecast` |
| `automl` | `POST /api/dataset/{id}/ml/run`, `POST /ml/predict` |
| `insights` | `GET /api/dataset/{id}/insights` |
| `ai_assist` (Ollama) | `POST /api/ai/*` (streamed via **SSE**) |
| `pdf_report` / `excel_report` | `POST /api/dataset/{id}/report.pdf` |
| `ml` (torch/GPU) | `GET /api/system/gpu` |

Key backend pieces:
- **Dataset store**: keep uploaded + cleaned DataFrames in a small server-side
  store (in-memory dict keyed by dataset id, persisted to a temp parquet file so
  it survives restarts). Same "session" idea you already have, just server-side.
- **Charts**: the frontend draws charts itself, so the API returns **data**
  (JSON arrays), not images. Your `chart_image` stays only for the PDF.
- **AI streaming**: stream Ollama tokens to the UI with **Server-Sent Events** so
  AI text "types out" live (a great cinematic moment).
- Tech: FastAPI + Uvicorn + Pydantic. Pure Python; runs offline.

Suggested layout:
```
backend/
  main.py                # FastAPI app + routes
  routers/ dataset.py clean.py eda.py forecast.py ml.py ai.py reports.py
  services/ store.py     # dataset registry
  core/                  # ← your existing modules, moved here unchanged
  reports/               # ← existing pdf/excel builders
```

---

## 3. Frontend — Next.js + React + TypeScript

The immersive layer. Stack and what each library does:

| Library | Role in the app |
|---|---|
| **Next.js + TypeScript + Tailwind** | App shell, routing, styling base |
| **Framer Motion** | Micro-interactions, card reveals, spring hovers, page transitions, animated counters |
| **GSAP + ScrollTrigger** | Cinematic scroll-driven storytelling (sections morph/reveal) |
| **Lenis** | Buttery smooth scrolling |
| **React Three Fiber + Drei** | The floating **3D Data Globe** centerpiece |
| **@react-three/postprocessing** | Bloom/glow for the globe & scene |
| **tsParticles** | Live ambient data-stream particles |
| **react-force-graph** | Animated force-directed network of metrics/relationships |
| **Matter.js** | Subtle physics (weight, momentum) on floating widgets |
| **SplitType** | Kinetic character-by-character headlines |
| **@shadergradient/react** | Living aurora/shader gradient backgrounds |
| **Recharts or visx or Nivo** | Charts that *animate in* (lines draw, bars rise) |
| **Zustand + TanStack Query** | UI state + server data fetching/caching |

The depth system (foreground / midground / background):
- **Background**: shader-gradient aurora + slow parallax + atmospheric haze.
- **Midground**: the 3D globe, particle streams, force-graph connections.
- **Foreground**: glassmorphic panels (frosted, blurred, layered) holding the
  actual analytics — your KPIs, charts, tables, insights.

Routes (each maps to a feature you already have):
```
/                → cinematic landing + globe + upload
/clean           → Clean & Prepare (glass panels, animated transitions)
/dashboard       → KPIs (breathing cards, counters), health
/explore         → EDA + correlation force-graph
/studio          → Chart Studio (charts that animate in)
/pivot  /forecast  /ml  /insights  /report
```

Charts: render with an animatable lib (lines draw themselves, bars rise, scatter
populates progressively, heatmaps fade in) — driven by the JSON the API returns.

---

## 4. Offline desktop packaging

- Develop first as a **local web app**: run FastAPI on `:8000`, Next.js on
  `:3000`, open the browser. Easiest to build and debug.
- Ship later with **Tauri** (small, modern): it bundles the built Next.js UI and
  launches the FastAPI backend as a **sidecar** (a PyInstaller'd executable).
  One `.exe`/installer, fully offline. (Electron is the heavier alternative.)
- **Ollama** stays exactly as now — a separate local service the backend calls.
- **PyTorch/GPU** stays in the backend for ML.

---

## 5. Phased roadmap (always something working)

- **Phase 0 — Scaffold.** Create the `backend/` (FastAPI) and `frontend/`
  (Next.js) folders. Move `core/` into the backend untouched. One endpoint
  (`/api/system/gpu`) + one page that calls it. *Proves the two halves talk.*
- **Phase 1 — Data pipeline.** Upload → clean → dashboard, end to end, with plain
  (un-styled) components. All your analytics flowing through the API.
- **Phase 2 — Core visuals.** Tailwind + glassmorphism + Framer Motion reveals +
  animated counters + the shader-gradient background. It starts to feel premium.
- **Phase 3 — Charts that live.** Animated charts for EDA / Studio / Forecast /
  ML, with progressive reveal.
- **Phase 4 — The centerpiece.** R3F 3D data globe + tsParticles streams +
  force-directed relationship graph.
- **Phase 5 — Cinematic motion.** Lenis smooth scroll + GSAP ScrollTrigger
  storytelling + SplitType kinetic headlines + Matter.js physics touches.
- **Phase 6 — Package.** Tauri desktop build, offline, installer.

Each phase is a working app you can run; we don't break things mid-flight.

---

## 6. Honest risks & considerations

- **Difficulty**: this is a big step up from Streamlit/Python. Expect to learn
  React/TypeScript along the way. I'll scaffold and explain each part.
- **Two processes**: dev means running backend *and* frontend (Tauri hides this
  later).
- **Performance**: 3D globe + particles + shaders are GPU-heavy; your RTX 3050
  handles them fine, but we'll keep effects tasteful so analytics stay readable.
- **Scope**: the literal "everything at once" isn't realistic; the phased plan is
  how real teams ship this.
- **Your current Streamlit app keeps working** the whole time — we build 2.0
  alongside it and only switch when it's ready.

---

## 7. Recommended first step

Start with **Phase 0**: I scaffold the `backend/` (FastAPI wrapping your existing
`core/` modules) and a minimal `frontend/` (Next.js) that fetches one endpoint —
so you can see the architecture running on your PC. From there we climb the
phases.

**Next decision for you:** want me to scaffold Phase 0 now (create the backend +
frontend skeleton and wire up the first endpoint), or review/adjust this plan
first?
