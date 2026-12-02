"""Central, safe access to API keys / settings.

Lookup order: Streamlit secret section, flat Streamlit secret, then environment.
Secret values are never displayed or logged.
"""
from __future__ import annotations

import os

<<<<<<< HEAD
# Default risk-free proxy used everywhere a live rate is unavailable (single source of truth).
DEFAULT_RF = 0.045
DEFAULT_VOL = 0.20

REQUIRED = {
    "alpaca": ("key_id", "secret_key"), "polygon": ("api_key",),
    "twelvedata": ("api_key",), "fred": ("api_key",), "llm": ("api_key",),
    "openrouter": ("api_key",), "nvidia": ("api_key",), "smtp": ("user", "password"),
}
LABELS = {"alpaca": "Alpaca", "polygon": "Polygon", "twelvedata": "Twelve Data",
          "fred": "FRED (risk-free rate)", "llm": "Legacy LLM", "openrouter": "OpenRouter",
          "nvidia": "NVIDIA NIM", "smtp": "SMTP (contact form)"}
# Groups used by the UI so that e.g. the Markets page only lists market-data connectors.
DATA_PROVIDERS = ("alpaca", "polygon", "twelvedata", "fred")
AI_PROVIDERS = ("openrouter", "nvidia", "llm")
=======
REQUIRED = {
    "alpaca": ("key_id", "secret_key"), "polygon": ("api_key",),
    "twelvedata": ("api_key",), "fred": ("api_key",), "llm": ("api_key",),
    "openrouter": ("api_key",), "nvidia": ("api_key",),
}
LABELS = {"alpaca": "Alpaca", "polygon": "Polygon", "twelvedata": "Twelve Data",
          "fred": "FRED (risk-free rate)", "llm": "Legacy LLM", "openrouter": "OpenRouter",
          "nvidia": "NVIDIA NIM"}
>>>>>>> cd6cb1beac15b47ecf211396834b41ccb4f0f6a8


def _clean(v):
    if v is None:
        return None
    value = str(v).strip()
    if not value or value.upper().startswith(("YOUR", "REPLACE", "CHANGE", "<")) or set(value) <= {"x", "X", "*", "."}:
        return None
    return value


def get(section: str, key: str, default=None):
    try:
        import streamlit as st
        secrets = st.secrets
        try:
            value = _clean(secrets[section][key])
            if value is not None:
                return value
        except Exception:
            pass
        try:
            value = _clean(secrets[f"{section}_{key}".upper()])
            if value is not None:
                return value
        except Exception:
            pass
    except Exception:
        pass
    value = _clean(os.environ.get(f"{section}_{key}".upper()))
    return value if value is not None else default


def is_configured(provider: str) -> bool:
    return all(get(provider, key) for key in REQUIRED.get(provider, ()))


<<<<<<< HEAD
def status(providers=None) -> dict:
    """Which providers have credentials (booleans only - never the values)."""
    return {p: is_configured(p) for p in (providers or REQUIRED)}
=======
def status() -> dict:
    return {provider: is_configured(provider) for provider in REQUIRED}
>>>>>>> cd6cb1beac15b47ecf211396834b41ccb4f0f6a8
