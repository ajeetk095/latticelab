import numpy as np
import pandas as pd

from api import market


def test_realised_vol_edge_cases():
    assert np.isnan(market.realised_vol(None))
    assert np.isnan(market.realised_vol(pd.DataFrame({"Close": [100.0]})))
    assert np.isnan(market.realised_vol(pd.DataFrame({"Close": [0.0, -1.0, np.nan]})))
    v = market.realised_vol(market.demo_history(100, 0.25, 200))
    assert 0.1 < v < 0.5


def test_demo_history_is_deterministic():
    a, b = market.demo_history(seed=5), market.demo_history(seed=5)
    assert a["Close"].equals(b["Close"]) and len(a) == 126


def test_failed_history_not_cached_for_long(monkeypatch):
    market.get_history.clear()
    calls = []

    def fake(symbol, period="6mo"):
        calls.append(symbol)
        return None, "boom"
    monkeypatch.setattr(market.providers, "fetch_yahoo", fake)
    assert market.get_history("ZZZ")[0] is None
    market.get_history("ZZZ")
    assert len(calls) == 1                       # short failure TTL still de-duplicates bursts
    assert market.FAIL_TTL < market.OK_TTL
    market.get_history.clear()


def test_invalid_symbol_rejected_before_network():
    from api import providers
    df, err = providers.fetch_yahoo("bad symbol; rm -rf")
    assert df is None and err == "invalid symbol"
