"""Central configuration access for market and AI provider secrets."""
from __future__ import annotations

import os

REQUIRED = {
    "alpaca": ("key_id", "secret_key"),
    "polygon": ("api_key",),
    "twelvedata": ("api_key",),
    "fred": ("api_key",),
    "openrouter": ("api_key",),
    "nvidia": ("api_key",),
}
LABELS = {
    "alpaca": "Alpaca", "polygon": "Polygon", "twelvedata": "Twelve Data",
    "fred": "FRED", "openrouter": "OpenRouter", "nvidia": "NVIDIA NIM",
}


def _clean(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.upper().startswith(("YOUR", "REPLACE", "CHANGE", "<")):
        return None
    if set(text) <= {"x", "X", "*", "."}:
        return None
    return text


def get(section: str, key: str, default=None):
    try:
        import streamlit as st
        secrets = st.secrets
        try:
            value = _clean(secrets[section][key])
            if value:
                return value
        except Exception:
            pass
        try:
            value = _clean(secrets[f"{section}_{key}".upper()])
            if value:
                return value
        except Exception:
            pass
    except Exception:
        pass
    value = _clean(os.getenv(f"{section}_{key}".upper()))
    return value if value is not None else default


def is_configured(provider: str) -> bool:
    return all(get(provider, key) for key in REQUIRED.get(provider, ()))


def status() -> dict:
    return {provider: is_configured(provider) for provider in REQUIRED}
