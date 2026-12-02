import os
from unittest import mock

import numpy as np
import pandas as pd
import requests

from api import providers as V
from utils import config

KEYS = {"ALPACA_KEY_ID": "AK123", "ALPACA_SECRET_KEY": "SECRET999", "POLYGON_API_KEY": "PGKEY", "TWELVEDATA_API_KEY": "TDKEY", "FRED_API_KEY": "FRKEY"}


class Resp:
    def __init__(self, js, status=200):
        self._js, self.status_code = js, status
    def json(self): return self._js
    def raise_for_status(self):
        if self.status_code >= 400:
            r = requests.Response(); r.status_code = self.status_code; r.url = "https://x/?apiKey=SECRET999"
            raise requests.HTTPError("boom https://x/?apiKey=SECRET999", response=r)


def _clean_env():
    return mock.patch.dict(os.environ, {k: "" for k in KEYS}, clear=False)


def test_config_ignores_placeholders_and_reads_env():
    with mock.patch.dict(os.environ, {"POLYGON_API_KEY": "YOUR_POLYGON_KEY", "FRED_API_KEY": "abc"}):
        assert not config.is_configured("polygon")
        assert config.is_configured("fred")
        assert config.get("fred", "api_key") == "abc"
    assert set(config.status()) == {"alpaca", "polygon", "twelvedata", "fred", "llm", "openrouter", "nvidia", "smtp"}
    assert set(config.status(config.DATA_PROVIDERS)) == {"alpaca", "polygon", "twelvedata", "fred"}


def test_safe_err_never_leaks_key():
    for code in (401, 403, 404, 429, 500):
        try:
            Resp({}, code).raise_for_status()
        except requests.HTTPError as e:
            msg = V.safe_err(e)
            assert "SECRET999" not in msg and "apikey" not in msg.lower() and "://" not in msg
            assert str(code) in msg
    assert V.safe_err(requests.Timeout("x?apiKey=zzz")) == "timeout"
    assert "zzz" not in V.safe_err(requests.ConnectionError("https://h/?apiKey=zzz"))


def test_is_plain_symbol():
    assert V.is_plain_symbol("SPY") and V.is_plain_symbol("BRK.B")
    assert not V.is_plain_symbol("^GSPC") and not V.is_plain_symbol("ES=F") and not V.is_plain_symbol("XU100.IS") and not V.is_plain_symbol("")


def test_alpaca_parse_and_headers():
    bars = {"bars": [{"t": f"2026-01-{d:02d}T05:00:00Z", "o": 1, "h": 2, "l": 1, "c": 100 + d, "v": 10} for d in range(1, 11)]}
    with mock.patch.dict(os.environ, KEYS), mock.patch("requests.get", return_value=Resp(bars)) as g:
        df, err = V.fetch_alpaca("SPY", "1mo")
    assert err is None and len(df) == 10 and df["Close"].iloc[-1] == 110 and df["Date"].dt.tz is None
    assert g.call_args.kwargs["headers"]["APCA-API-KEY-ID"] == "AK123"
    assert "SECRET999" not in str(g.call_args.kwargs["params"])


def test_alpaca_without_keys_and_http_error():
    with _clean_env():
        assert V.fetch_alpaca("SPY")[1] == "keys not configured"
    with mock.patch.dict(os.environ, KEYS), mock.patch("requests.get", return_value=Resp({}, 401)):
        df, err = V.fetch_alpaca("SPY")
    assert df is None and "401" in err and "SECRET999" not in err


def test_polygon_and_twelvedata_parse():
    ms = int(pd.Timestamp("2026-01-02").timestamp() * 1000)
    pj = {"results": [{"t": ms + i * 86400000, "o": 1, "h": 2, "l": 1, "c": 50 + i, "v": 5} for i in range(8)]}
    tj = {"status": "ok", "values": [{"datetime": f"2026-02-{d:02d}", "open": "1", "high": "2", "low": "1", "close": str(20 + d), "volume": "9"} for d in range(1, 9)]}
    with mock.patch.dict(os.environ, KEYS), mock.patch("requests.get", return_value=Resp(pj)):
        df, err = V.fetch_polygon("AAPL")
    assert err is None and len(df) == 8 and df["Close"].iloc[0] == 50
    with mock.patch.dict(os.environ, KEYS), mock.patch("requests.get", return_value=Resp(tj)):
        df, err = V.fetch_twelvedata("AAPL")
    assert err is None and len(df) == 8 and df["Close"].iloc[-1] == 28
    with mock.patch.dict(os.environ, KEYS), mock.patch("requests.get", return_value=Resp({"status": "error", "code": 401, "message": "bad"})):
        assert V.fetch_twelvedata("AAPL")[0] is None


def test_fred_skips_missing_observations():
    js = {"observations": [{"date": "2026-03-03", "value": "."}, {"date": "2026-03-02", "value": "4.25"}]}
    with mock.patch.dict(os.environ, KEYS), mock.patch("requests.get", return_value=Resp(js)):
        rate, asof, err = V.fetch_fred_rate()
    assert abs(rate - 0.0425) < 1e-12 and asof == "2026-03-02" and err is None


def test_plan_routing():
    with _clean_env():
        assert V.plan(V.SRC_AUTO, "^GSPC", "SPY") == [(V.SRC_YAHOO, "^GSPC")]
        assert V.plan(V.SRC_DEMO, "^GSPC", "SPY") == []
        assert V.plan(V.SRC_ALPACA, "^GSPC", "") == []                    # keyed sources need a plain ticker
        assert V.plan(V.SRC_AUTO, "", "") == []
    with mock.patch.dict(os.environ, KEYS):
        p = V.plan(V.SRC_AUTO, "^GSPC", "SPY")
        assert p[0] == (V.SRC_ALPACA, "SPY") and p[-1] == (V.SRC_YAHOO, "^GSPC")
        assert V.plan(V.SRC_ALPACA, "^GSPC", "SPY") == [(V.SRC_ALPACA, "SPY")]


def test_fetch_best_falls_back_to_demo_and_is_deterministic():
    boom = lambda s, p: (None, "network unreachable")
    with _clean_env(), mock.patch.dict(V.CONNECTORS, {V.SRC_YAHOO: boom}):
        a = V.fetch_best("^NSEI", "", "6mo", V.SRC_AUTO)
        b = V.fetch_best("^NSEI", "", "6mo", V.SRC_AUTO)
        c = V.fetch_best("^HSI", "", "6mo", V.SRC_AUTO)
        none = V.fetch_best("", "", "6mo", V.SRC_AUTO)
    assert a.demo and a.source == V.SRC_DEMO and "network unreachable" in a.errors[0]
    assert np.allclose(a.df["Close"], b.df["Close"]) and not np.allclose(a.df["Close"], c.df["Close"])
    assert none.demo and any("No ticker" in e for e in none.errors)
    assert (a.df["Close"] > 0).all() and len(a.df) > 30


def test_fetch_best_live_path():
    good = pd.DataFrame({"Date": pd.bdate_range("2026-01-01", periods=30), "Open": 1.0, "High": 1.0, "Low": 1.0, "Close": np.linspace(100, 110, 30), "Volume": 1.0})
    with _clean_env(), mock.patch.dict(V.CONNECTORS, {V.SRC_YAHOO: lambda s, p: (good, None)}):
        r = V.fetch_best("^GSPC", "SPY", "6mo", V.SRC_YAHOO)
    assert not r.demo and r.source == V.SRC_YAHOO and r.ticker == "^GSPC"


def test_atm_implied_vol_ignores_junk():
    calls = pd.DataFrame({"strike": [95, 100, 105], "impliedVolatility": [0.30, 0.00001, 0.25]})
    puts = pd.DataFrame({"strike": [95, 100, 105], "impliedVolatility": [0.28, 0.22, 0.27]})
    assert abs(V.atm_implied_vol({"calls": calls, "puts": puts}, 100.2) - 0.22) < 1e-9
    assert V.atm_implied_vol({"calls": calls.iloc[0:0], "puts": calls.iloc[1:2]}, 100) is None
