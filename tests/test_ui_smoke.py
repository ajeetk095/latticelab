"""Render every page headlessly (offline -> demo data) and drive the key interactions."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parent.parent
VIEWS = ["overview", "price", "markets", "analyze", "ask", "learn", "research", "about"]


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """Never touch the network in tests: every provider reports failure, so pages fall back to demo data."""
    from api import market, providers
    monkeypatch.setattr(providers, "fetch_yahoo", lambda *a, **k: (None, "offline"))
    monkeypatch.setattr(providers, "fetch_option_chain", lambda *a, **k: (None, "offline"))
    monkeypatch.setattr(providers, "fetch_risk_free", lambda *a, **k: (None, "", "offline"))
    market.clear_all()


def run(view, **kw):
    return AppTest.from_file(str(ROOT / "views" / f"{view}.py"), default_timeout=60).run(**kw)


@pytest.mark.parametrize("view", VIEWS)
def test_every_page_renders_without_exception(view):
    at = run(view)
    assert not at.exception, [str(e.value) for e in at.exception]


def test_app_shell_renders():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception


def test_price_inputs_drive_the_result():
    at = run("price")
    assert at.metric[0].value == "4.6050"                        # reference run
    at.number_input[3].set_value(40.0).run()                      # volatility %
    assert not at.exception and at.metric[0].value != "4.6050"


def test_infeasible_inputs_show_message_not_traceback():
    at = run("price")
    at.number_input[3].set_value(1.0).run()                       # sigma 1 %
    at.number_input[2].set_value(25.0).run()                      # r 25 %
    at.number_input[4].set_value(10.0).run()                      # T 10 y
    at.number_input[5].set_value(3).run()                         # N 3
    assert not at.exception and any("cannot be priced" in e.value for e in at.error)


def test_shared_scenario_survives_page_switch():
    from utils import state
    at = run("price")
    at.number_input[1].set_value(120.0).run()
    assert at.session_state["scn"]["K"] == 120.0
    at2 = AppTest.from_file(str(ROOT / "views" / "analyze.py"), default_timeout=60)
    at2.session_state["scn"] = dict(at.session_state["scn"])
    at2.run()
    assert at2.number_input[1].value == 120.0 and not at2.exception
    assert state.clamp({"S0": 5e12, "sigma": 9})["S0"] == state.LIMITS["S0"][1]


def test_index_level_spot_does_not_crash():
    """v1.1 crashed for S0 > 10,000 (Nifty, Bovespa...) because the spot input had a hard max."""
    from utils import state
    at = AppTest.from_file(str(ROOT / "views" / "price.py"), default_timeout=60)
    at.session_state["scn"] = state.clamp({"S0": 130000.0, "K": 130000.0})
    at.run()
    assert not at.exception


def test_analyze_sections_all_compute():
    at = run("analyze")
    for name in ["Strikes & parity", "Hedging", "Asian option", "Explain", "Model quality", "Convergence"]:
        at.session_state["an_view"] = name
        at.run()
        assert not at.exception, (name, [str(e.value) for e in at.exception])
