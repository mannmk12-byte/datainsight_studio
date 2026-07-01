"""
Optional AI Assist via Ollama (local, offline AI).

Why Ollama: it runs an open LLM (Llama, Mistral, etc.) directly on the user's
own computer — free, no API key, no account, and the data never leaves the
machine, so the app stays fully offline and private.

Design principles:
  * Talks to the local Ollama server (default http://localhost:11434) using only
    the Python standard library (urllib) — no extra pip packages.
  * Degrades GRACEFULLY: if Ollama isn't installed/running, the model isn't
    downloaded, or anything fails, every function returns None and the app falls
    back to its built-in offline rule-based writing.
  * Prompts are fed the REAL, pre-computed figures and told to use only those —
    the AI elaborates on facts, it does not invent numbers.

Setup for the user (one time):
  1. Install Ollama from https://ollama.com  (it then runs in the background).
  2. Download the default model in a terminal:  ollama pull qwen3:8b
"""
from __future__ import annotations

import json
import os
import urllib.request

DEFAULT_MODEL = "qwen3:8b"     # default model; needs ~6 GB+ VRAM for full GPU speed
DEFAULT_HOST = "http://localhost:11434"

SYSTEM = (
    "You are a senior data analyst. "
    "Use ONLY the figures and facts provided in the prompt — never invent or "
    "estimate numbers that aren't given. Be clear, specific and insightful. "
    "Write in plain, flowing prose (no markdown headings, no bullet symbols)."
)


def _aud(audience: str) -> str:
    """Prefix that tailors the writing to the detected audience/domain."""
    return (f"Write specifically for {audience}, using the tone, vocabulary and "
            f"framing appropriate for that audience. " if audience else "")


def detect_dataset_context(facts: str) -> str | None:
    """Use the AI to guess the dataset's domain and who the report should target
    (e.g. 'a physician / clinical audience' for medical data)."""
    user = (
        "Look at this dataset's columns and sample rows and identify its domain and "
        "the most appropriate professional audience for a report about it. Reply with "
        "ONE short phrase only, like 'a physician / clinical audience', "
        "'a business / commercial audience', 'a marketing team', 'a financial "
        "analyst', 'a sports analyst', or 'a general audience'. No explanation.\n\n"
        + facts
    )
    out = chat(user, max_tokens=40, temperature=0.2)
    if not out:
        return None
    return out.strip().strip('".').splitlines()[0][:80]


def _host() -> str:
    try:
        import streamlit as st
        h = st.session_state.get("ollama_host")
        if h:
            return h.rstrip("/")
    except Exception:
        pass
    return os.environ.get("OLLAMA_HOST", DEFAULT_HOST).rstrip("/")


def _model() -> str:
    try:
        import streamlit as st
        return st.session_state.get("ollama_model", DEFAULT_MODEL)
    except Exception:
        return DEFAULT_MODEL


def _get(path: str, timeout: float = 0.4):
    with urllib.request.urlopen(_host() + path, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _post(path: str, payload: dict, timeout: float = 180):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(_host() + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _server_up() -> tuple[bool, list[str]]:
    """Return (reachable, [installed model names])."""
    try:
        tags = _get("/api/tags", timeout=0.4)
        return True, [m.get("name", "") for m in tags.get("models", [])]
    except Exception:
        return False, []


def available() -> bool:
    """True if the local Ollama server is reachable (fast localhost check)."""
    up, _ = _server_up()
    return up


def chat(user: str, system: str = SYSTEM, max_tokens: int = 600,
         temperature: float = 0.4) -> str | None:
    try:
        resp = _post("/api/chat", {
            "model": _model(),
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        })
        return (resp.get("message", {}).get("content", "") or "").strip() or None
    except Exception:
        return None


def test_connection() -> tuple[bool, str]:
    """Used by the settings panel to validate Ollama + the chosen model."""
    up, models = _server_up()
    if not up:
        return False, (f"Can't reach Ollama at {_host()}. Install it from "
                       "ollama.com and make sure it's running.")
    m = _model()
    base = m.split(":")[0]
    if models and not any(x == m or x.split(":")[0] == base for x in models):
        have = ", ".join(models) if models else "none"
        return False, (f"Ollama is running, but model '{m}' isn't downloaded "
                       f"(installed: {have}). In a terminal run:  ollama pull {m}")
    return True, f"Connected ✓  (local model: {m})"


# ----------------------------------------------------------------------
# High-level helpers (return None -> caller uses offline fallback)
# ----------------------------------------------------------------------
_BULLET_INSTRUCTION = (
    "Format your response as a short label followed by bullet points. "
    "Each bullet must start with '• ' on its own line. "
    "Group bullets under bold labels like '**What it shows**', "
    "'**Key findings**', '**Red flags**', '**Next steps**' — "
    "no prose paragraphs, no markdown headings with #, just labeled bullet groups. "
    "Use ONLY the facts provided — do not invent numbers.\n\n"
)


def write_chart_story(chart_type: str, title: str, facts: str,
                      audience: str = "") -> str | None:
    user = (
        _aud(audience) +
        f"Analyse this {chart_type} chart titled \"{title}\" and explain it clearly "
        f"for a non-technical reader. Cover: what the chart shows, the key pattern or "
        f"trend, any risk or anomaly, and one concrete action to take. "
        + _BULLET_INSTRUCTION + facts
    )
    return chat(user, max_tokens=480)


def write_report_summary(context: str, audience: str = "") -> str | None:
    user = (
        _aud(audience) +
        "Write an executive summary for a data report covering: what the dataset "
        "represents, overall data quality, the 2-3 most important findings, and "
        "2-3 practical recommendations. "
        + _BULLET_INSTRUCTION + context
    )
    return chat(user, max_tokens=580)


def write_forecast_analysis(facts: str, audience: str = "") -> str | None:
    user = (
        _aud(audience) +
        "Analyse this forecast. Cover: the trend and seasonality (if any), the "
        "projected outcome, how much to trust it given back-test accuracy, key "
        "assumptions and risks, and one recommended action. "
        + _BULLET_INSTRUCTION + facts
    )
    return chat(user, max_tokens=500)


def write_ml_analysis(facts: str, audience: str = "") -> str | None:
    user = (
        _aud(audience) +
        "Explain this machine-learning result to a non-technical reader. Cover: "
        "how the best model was chosen, why it won, how it works in plain terms, "
        "which features mattered most, what to do next, and any important caveats. "
        + _BULLET_INSTRUCTION + facts
    )
    return chat(user, max_tokens=700)


def write_ml_plot_explanation(plot_name: str, facts: str,
                              audience: str = "") -> str | None:
    """Detailed bullet-point AI explanation of a specific ML visualisation plot."""
    user = (
        _aud(audience) +
        f"Explain the '{plot_name}' chart to a non-technical reader. Cover:\n"
        f"• What this type of chart measures and why it matters\n"
        f"• What the specific values and patterns here actually mean\n"
        f"• Whether the model is performing well or has weaknesses — and what in "
        f"the chart tells you that\n"
        f"• Any red flags (e.g. class imbalance, overfitting, high residual spread, "
        f"poor precision on a class)\n"
        f"• 1-2 specific, actionable next steps\n"
        + _BULLET_INSTRUCTION + facts
    )
    return chat(user, max_tokens=950)


def write_stats_explanation(facts: str, audience: str = "") -> str | None:
    user = (
        _aud(audience) +
        "Explain this statistical summary to a non-technical reader. Cover: what the "
        "mean and median reveal (and what a gap between them implies), what the "
        "standard deviation says about spread, what skewness and kurtosis mean for "
        "this data, which columns are most variable or unusual, and what this means "
        "in practice for analysis. "
        + _BULLET_INSTRUCTION + facts
    )
    return chat(user, max_tokens=680)


def resolve_abbreviations(column_names: list[str]) -> dict[str, str] | None:
    """Ask the local AI to guess the full names for abbreviated column names.

    Returns {abbreviated_name: suggested_full_name} or None on failure.
    """
    cols = ", ".join(column_names)
    user = (
        "Below is a list of abbreviated column names from a dataset. For each one "
        "that looks like an abbreviation or shorthand, suggest the most likely full "
        "name. If a name already looks complete, keep it as-is.\n\n"
        "Reply ONLY as a JSON object mapping each original name to its full name. "
        "Example: {\"alco\": \"Alcohol\", \"gluc\": \"Glucose\", \"age\": \"Age\"}\n\n"
        "No explanation, no markdown, just the JSON.\n\n"
        f"Column names: {cols}"
    )
    raw = chat(user, max_tokens=800, temperature=0.1)
    if not raw:
        return None
    # Extract JSON from the response (the model may wrap it in ```json blocks)
    import re
    match = re.search(r"\{[^}]+\}", raw, re.DOTALL)
    if not match:
        return None
    try:
        result = json.loads(match.group())
        # Only keep entries where the suggestion differs from the original
        return {k: v for k, v in result.items()
                if isinstance(v, str) and v.strip() and k.strip().lower() != v.strip().lower()}
    except (json.JSONDecodeError, TypeError):
        return None


def decode_encoded_values(column_name: str, unique_values: list,
                          sample_rows: str = "") -> dict | None:
    """Ask the local AI to guess what numeric codes mean in a column.

    For example, a column called 'gender' with values [1, 2] likely means
    1=Male, 2=Female. Returns {value: label} or None on failure.
    """
    vals_str = ", ".join(str(v) for v in unique_values)
    user = (
        f"A dataset column named \"{column_name}\" contains these coded numeric "
        f"values: {vals_str}\n"
    )
    if sample_rows:
        user += f"\nHere are a few sample rows for context:\n{sample_rows}\n"
    user += (
        "\nWhat does each number most likely represent? Reply ONLY as a JSON "
        "object mapping each number (as a string key) to its label. "
        "Example: {\"1\": \"Male\", \"2\": \"Female\"}\n"
        "If you are not confident, return an empty object {}. "
        "No explanation, no markdown, just the JSON."
    )
    raw = chat(user, max_tokens=400, temperature=0.1)
    if not raw:
        return None
    import re as _re
    match = _re.search(r"\{[^}]*\}", raw, _re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group())
    except (json.JSONDecodeError, TypeError):
        return None
