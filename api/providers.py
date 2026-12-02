"""Low-level market-data connectors (no Streamlit import -> unit-testable).

Every connector returns ``(DataFrame | None, error | None)`` with columns Date, Open, High, Low, Close, Volume.
Errors are scrubbed: they never contain URLs, query strings or key material.

Connectors implemented
  * Yahoo Finance (yfinance)  - free, no key. Indices, futures, ETFs, stocks, option chains.
  * Alpaca  Market Data v2    - needs [alpaca] key_id + secret_key. US stocks/ETFs (IEX feed by default).
  * Polygon aggregates v2     - needs [polygon] api_key. US stocks/ETFs.
  * Twelve Data time_series   - needs [twelvedata] api_key. Plain tickers.
  * FRED DGS3MO               - needs [fred] api_key. USD 3-month Treasury (risk-free proxy).
Anything else (e.g. a broker's private API) must be added here as one more function + entry in CONNECTORS.
"""
from __future__ import annotations

import datetime as dt
import math
import re
import zlib
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import requests

from utils import config

TIMEOUT = 12
PERIOD_DAYS = {"1mo": 31, "3mo": 93, "6mo": 186, "1y": 366, "2y": 731}
SRC_AUTO = "Auto (best available)"
SRC_YAHOO = "Yahoo Finance (free)"
SRC_ALPACA = "Alpaca"
SRC_POLYGON = "Polygon"
SRC_TWELVE = "Twelve Data"
SRC_DEMO = "Demo (offline)"
SOURCES = [SRC_AUTO, SRC_YAHOO, SRC_ALPACA, SRC_POLYGON, SRC_TWELVE, SRC_DEMO]
_KEYED = {SRC_ALPACA: "alpaca", SRC_POLYGON: "polygon", SRC_TWELVE: "twelvedata"}
COLS = ["Date", "Open", "High", "Low", "Close", "Volume"]


@dataclass
class FetchResult:
    df: pd.DataFrame
    source: str
    ticker: str
    demo: bool
    errors: list = field(default_factory=list)
    fetched_at: str = ""


# ----------------------------------------------------------------------------- helpers
def safe_err(e: Exception) -> str:
    """Error text without URLs/keys (requests exceptions embed the full URL incl. ?apiKey=...)."""
    if isinstance(e, requests.HTTPError) and e.response is not None:
        code = e.response.status_code
        hint = {401: "unauthorised - check the key", 403: "forbidden - plan/permissions", 404: "symbol not found",
                429: "rate limit reached"}.get(code, "")
        return f"HTTP {code}" + (f" ({hint})" if hint else "")
    if isinstance(e, requests.Timeout):
        return "timeout"
    if isinstance(e, requests.ConnectionError):
        return "network unreachable"
    return type(e).__name__


def is_plain_symbol(sym: str) -> bool:
    """Plain US-style ticker (AAPL, SPY, BRK.B) - what Alpaca/Polygon/Twelve Data expect."""
    return bool(sym) and bool(re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", sym))


def _normalise(df: pd.DataFrame):
    if df is None or df.empty:
        return None, "no rows returned"
    for c in COLS:
        if c not in df.columns:
            df[c] = np.nan
    df = df[COLS].copy()
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    try:
        df["Date"] = df["Date"].dt.tz_localize(None)
    except (TypeError, AttributeError):
        pass
    for c in COLS[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["Date", "Close"]).sort_values("Date").drop_duplicates("Date")
    df = df[df["Close"] > 0]
    if len(df) < 5:
        return None, f"only {len(df)} usable rows"
    return df.reset_index(drop=True), None


def _days(period: str) -> int:
    return PERIOD_DAYS.get(period, 186)


# ----------------------------------------------------------------------------- connectors
def fetch_yahoo(symbol: str, period: str = "6mo"):
    if not re.fullmatch(r"[A-Za-z0-9^.\-=]{1,20}", symbol or ""):
        return None, "invalid symbol"
    try:
        import yfinance as yf
        df = yf.Ticker(symbol).history(period=period, auto_adjust=True, timeout=TIMEOUT)
        if df is None or df.empty:
            return None, "no data (bad symbol, market closed or rate-limited)"
        df = df.reset_index()
        return _normalise(df)
    except Exception as e:
        return None, safe_err(e)


def fetch_alpaca(symbol: str, period: str = "6mo"):
    kid, sec = config.get("alpaca", "key_id"), config.get("alpaca", "secret_key")
    if not (kid and sec):
        return None, "keys not configured"
    start = (dt.datetime.now(dt.UTC) - dt.timedelta(days=_days(period))).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = requests.get(f"https://data.alpaca.markets/v2/stocks/{symbol}/bars",
                         headers={"APCA-API-KEY-ID": kid, "APCA-API-SECRET-KEY": sec},
                         params={"timeframe": "1Day", "start": start, "limit": 10000, "adjustment": "all",
                                 "feed": config.get("alpaca", "feed", "iex"), "sort": "asc"}, timeout=TIMEOUT)
        r.raise_for_status()
        bars = r.json().get("bars") or []
        df = pd.DataFrame(bars).rename(columns={"t": "Date", "o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
        return _normalise(df)
    except Exception as e:
        return None, safe_err(e)


def fetch_polygon(symbol: str, period: str = "6mo"):
    key = config.get("polygon", "api_key")
    if not key:
        return None, "key not configured"
    end = dt.date.today()
    start = end - dt.timedelta(days=_days(period))
    try:
        r = requests.get(f"https://api.polygon.io/v2/aggs/ticker/{symbol}/range/1/day/{start}/{end}",
                         params={"adjusted": "true", "sort": "asc", "limit": 50000, "apiKey": key}, timeout=TIMEOUT)
        r.raise_for_status()
        res = r.json().get("results") or []
        df = pd.DataFrame(res).rename(columns={"t": "Date", "o": "Open", "h": "High", "l": "Low", "c": "Close", "v": "Volume"})
        if not df.empty:
            df["Date"] = pd.to_datetime(df["Date"], unit="ms")
        return _normalise(df)
    except Exception as e:
        return None, safe_err(e)


def fetch_twelvedata(symbol: str, period: str = "6mo"):
    key = config.get("twelvedata", "api_key")
    if not key:
        return None, "key not configured"
    try:
        r = requests.get("https://api.twelvedata.com/time_series",
                         params={"symbol": symbol, "interval": "1day", "outputsize": int(_days(period) * 0.72) + 5,
                                 "order": "asc", "apikey": key}, timeout=TIMEOUT)
        r.raise_for_status()
        j = r.json()
        if j.get("status") == "error":
            return None, f"API error {j.get('code', '')}".strip()
        df = pd.DataFrame(j.get("values") or []).rename(columns={"datetime": "Date", "open": "Open", "high": "High",
                                                                  "low": "Low", "close": "Close", "volume": "Volume"})
        return _normalise(df)
    except Exception as e:
        return None, safe_err(e)


CONNECTORS = {SRC_YAHOO: fetch_yahoo, SRC_ALPACA: fetch_alpaca, SRC_POLYGON: fetch_polygon, SRC_TWELVE: fetch_twelvedata}


def demo_history(ticker: str, days: int = 126, sigma: float = 0.22) -> pd.DataFrame:
    """Deterministic synthetic GBM series, seeded by the ticker so each market looks different but is stable."""
    seed = zlib.crc32((ticker or "demo").encode()) % 100000
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0003, sigma / math.sqrt(252), days)
    px = 100.0 * np.exp(np.cumsum(r))
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    return pd.DataFrame({"Date": dates, "Open": px, "High": px, "Low": px, "Close": px, "Volume": 0.0})


def plan(source: str, ticker: str, alt: str):
    """Ordered list of (connector name, symbol) to try."""
    ticker, alt = (ticker or "").strip().upper(), (alt or "").strip().upper()
    if source == SRC_DEMO or not (ticker or alt):
        return []
    plain = alt if is_plain_symbol(alt) else (ticker if is_plain_symbol(ticker) else "")
    if source == SRC_AUTO:
        steps = [(n, plain) for n, p in _KEYED.items() if plain and config.is_configured(p)]
        if ticker:
            steps.append((SRC_YAHOO, ticker))
        return steps
    if source == SRC_YAHOO:
        return [(SRC_YAHOO, ticker or alt)]
    if source in _KEYED:
        return [(source, plain)] if plain else []
    return []


def fetch_best(ticker: str, alt: str = "", period: str = "6mo", source: str = SRC_AUTO) -> FetchResult:
    errors: list[str] = []
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    steps = plan(source, ticker, alt)
    if not steps and source in _KEYED:
        errors.append(f"{source}: needs a plain US-style ticker (e.g. SPY, AAPL); '{ticker}' is not supported by this source")
    for name, sym in steps:
        df, err = CONNECTORS[name](sym, period)
        if df is not None:
            return FetchResult(df, name, sym, False, errors, now)
        errors.append(f"{name} ({sym}): {err}")
    if source not in (SRC_DEMO,) and not steps and not ticker and not alt:
        errors.append("No ticker is mapped for this market. Type one in 'Ticker override' or use Demo mode.")
    label = (ticker or alt or "demo").upper()
    return FetchResult(demo_history(label, _days_to_bars(period)), SRC_DEMO, label, True, errors, now)


def _days_to_bars(period: str) -> int:
    return max(30, int(_days(period) * 0.69))


# ----------------------------------------------------------------------------- rates & option chains
def fetch_fred_rate(series: str = "DGS3MO"):
    """Latest FRED observation as a decimal. Returns (rate, as_of, error)."""
    key = config.get("fred", "api_key")
    if not key:
        return None, None, "key not configured"
    try:
        r = requests.get("https://api.stlouisfed.org/fred/series/observations",
                         params={"series_id": series, "api_key": key, "file_type": "json",
                                 "sort_order": "desc", "limit": 10}, timeout=TIMEOUT)
        r.raise_for_status()
        for o in r.json().get("observations", []):
            try:
                return float(o["value"]) / 100.0, o["date"], None
            except (ValueError, KeyError):
                continue                                   # FRED uses "." for missing days
        return None, None, "no numeric observation"
    except Exception as e:
        return None, None, safe_err(e)


def fetch_risk_free():
    """(rate, label, error). FRED 3M Treasury if keyed, else Yahoo ^IRX (13-week bill)."""
    rate, asof, err = fetch_fred_rate()
    if rate is not None:
        return rate, f"FRED DGS3MO ({asof})", None
    df, err2 = fetch_yahoo("^IRX", "1mo")
    if df is not None:
        v = float(df["Close"].iloc[-1]) / 100.0
        if 0 <= v < 0.5:
            return v, "Yahoo ^IRX (13-week T-bill)", None
    return None, "", err2 or err


YAHOO_CHAIN_SYMBOL = {"^GSPC": "^SPX"}          # Yahoo lists S&P 500 index options under ^SPX


def fetch_option_chain(ticker: str, min_days: int = 14):
    """Nearest expiry >= min_days from Yahoo. Returns (dict | None, error | None)."""
    try:
        import yfinance as yf
        t = yf.Ticker(YAHOO_CHAIN_SYMBOL.get(ticker, ticker))
        exps = list(t.options or [])
        if not exps:
            return None, "no listed options on Yahoo for this symbol"
        today = dt.date.today()
        pick = next((e for e in exps if (dt.date.fromisoformat(e) - today).days >= min_days), exps[-1])
        oc = t.option_chain(pick)
        return {"expiry": pick, "calls": oc.calls.copy(), "puts": oc.puts.copy()}, None
    except Exception as e:
        return None, safe_err(e)


def atm_implied_vol(chain: dict, spot: float):
    """Average of nearest-strike call/put implied vol, ignoring junk (<2%) quotes. None if unusable."""
    vols = []
    for side in ("calls", "puts"):
        d = chain[side]
        if d is None or d.empty or "impliedVolatility" not in d:
            continue
        row = d.iloc[(d["strike"] - spot).abs().argsort().iloc[0]]
        v = float(row["impliedVolatility"])
        if math.isfinite(v) and 0.02 < v < 5:
            vols.append(v)
    return float(np.mean(vols)) if vols else None
