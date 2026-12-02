"""Market-data facade: cached, Streamlit-free wrappers around ``api.providers``.

* Successes are cached for minutes; failures / demo fallbacks only for seconds (see ``utils.cache``), so a
  transient outage never sticks for the full TTL and a flaky network is not hammered on every rerun.
* ``nonce`` is part of the cache key: bump it (the "Fetch fresh data" button) to bypass the cache.
* Cached frames are shared - copy before mutating.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from api import providers
from utils.cache import ttl_cache

OK_TTL, FAIL_TTL = 300, 20          # seconds


@ttl_cache(lambda res: FAIL_TTL if res[0] is None else OK_TTL)
def get_history(ticker: str, period: str = "6mo"):
    """Return a cleaned (DataFrame, error) pair (legacy single-source Yahoo helper)."""
    df, err = providers.fetch_yahoo(ticker, period)
    return (df, None) if df is not None else (None, err)


@ttl_cache(lambda res: FAIL_TTL if res[0] is None else 3600)
def get_risk_free():
    """(rate, error) from Yahoo ^IRX (13-week T-bill)."""
    df, err = get_history("^IRX", "5d")
    if df is None:
        return None, err
    value = float(df["Close"].iloc[-1]) / 100
    if not np.isfinite(value) or not 0 <= value < 1:
        return None, "The risk-free feed returned an invalid rate."
    return value, None


def demo_history(S0=100.0, sigma=0.25, days=126, seed=11):
    """Deterministic synthetic GBM series used when live data is unavailable."""
    rng = np.random.default_rng(seed)
    returns = rng.normal(0.0003, sigma / np.sqrt(252), days)
    prices = S0 * np.exp(np.cumsum(returns))
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    return pd.DataFrame({"Date": dates, "Close": prices})


def realised_vol(df, window=30):
    """Annualised realised volatility; return NaN when fewer than two valid prices exist."""
    if df is None or "Close" not in df:
        return float("nan")
    close = pd.to_numeric(df["Close"], errors="coerce")
    close = close.replace([np.inf, -np.inf], np.nan).dropna()
    close = close[close > 0]
    if len(close) < 2:
        return float("nan")
    returns = np.log(close).diff().dropna().tail(window)
    value = float(returns.std() * np.sqrt(252))
    return value if np.isfinite(value) else float("nan")


# ----------------------------------------------------------------------------- multi-provider layer
@ttl_cache(lambda res: FAIL_TTL if res.demo else OK_TTL, maxsize=64)
def get_market_data(ticker: str, alt_ticker: str, period: str, source: str, nonce: int = 0):
    """Normalised provider data (``FetchResult``) or a clearly flagged synthetic demo series."""
    return providers.fetch_best(ticker, alt_ticker, period, source)


@ttl_cache(lambda res: FAIL_TTL if res[0] is None else 3600)
def get_risk_free_any(nonce: int = 0):
    """(rate, source label, error), using FRED or Yahoo where available."""
    return providers.fetch_risk_free()


@ttl_cache(lambda res: FAIL_TTL if res[0] is None else 600)
def get_option_chain(ticker: str, nonce: int = 0):
    """Nearest-expiry Yahoo option chain when available."""
    return providers.fetch_option_chain(ticker)


def clear_all():
    for fn in (get_history, get_risk_free, get_market_data, get_risk_free_any, get_option_chain):
        fn.clear()
