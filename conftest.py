"""pytest bootstrap: make the project importable and isolate tests from the host environment."""
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SECRET_ENV = ("ALPACA_", "POLYGON_", "TWELVEDATA_", "FRED_", "LLM_", "OPENROUTER_", "NVIDIA_", "SMTP_")


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    """No real credentials leak into tests, and AI-provider cool-downs never leak between tests."""
    for name in list(os.environ):
        if name.startswith(SECRET_ENV):
            monkeypatch.delenv(name, raising=False)
    from utils import assistant
    assistant._cooldown.clear()
    yield
    assistant._cooldown.clear()
