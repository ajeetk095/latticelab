"""Central, safe access to API keys / settings.

Lookup order for ``get("alpaca", "key_id")``:
  1. ``st.secrets["alpaca"]["key_id"]``      (preferred - the [alpaca] table in .streamlit/secrets.toml)
  2. ``st.secrets["ALPACA_KEY_ID"]``         (flat key)
  3. environment variable ``ALPACA_KEY_ID``  (Docker / Render / Railway / HF Spaces)

Rules: secret values are NEVER returned to the UI, logged or put in error messages. The UI only
ever asks ``is_configured(...)``. Works without Streamlit (tests) and without a secrets file.
"""
from __future__ import annotations
import os

# provider -> keys that must all be present for it to count as "configured"
REQUIRED = {
    "alpaca": ("key_id", "secret_key"),
    "polygon": ("api_key",),
    "twelvedata": ("api_key",),
    "fred": ("api_key",),
    "llm": ("api_key",),
}
LABELS = {"alpaca": "Alpaca", "polygon": "Polygon", "twelvedata": "Twelve Data",
          "fred": "FRED (risk-free rate)", "llm": "AI assistant (LLM)"}


def _clean(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.upper().startswith(("YOUR", "REPLACE", "CHANGE", "<")) or set(s) <= {"x", "X", "*", "."}:
        return None                       # empty or still the placeholder from the .example file
    return s


def get(section: str, key: str, default=None):
    try:
        import streamlit as st
        sec = st.secrets
        try:
            val = _clean(sec[section][key])
            if val is not None:
                return val
        except Exception:
            pass
        try:
            val = _clean(sec[f"{section}_{key}".upper()])
            if val is not None:
                return val
        except Exception:
            pass
    except Exception:
        pass                              # no streamlit / no secrets file -> fall through to env
    val = _clean(os.environ.get(f"{section}_{key}".upper()))
    return val if val is not None else default


def is_configured(provider: str) -> bool:
    return all(get(provider, k) for k in REQUIRED.get(provider, ()))


def status() -> dict:
    """{provider: bool}. Safe to display (contains no secrets)."""
    return {p: is_configured(p) for p in REQUIRED}
