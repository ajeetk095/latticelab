"""Free, key-less market data with a clearly labelled synthetic fallback."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st


@st.cache_data(ttl=300, show_spinner=False)
def get_history(ticker: str, period: str = "6mo"):
    """Return a cleaned (DataFrame, error) pair; invalid quotes become a safe fallback signal."""
    try:
        import yfinance as yf

        df = yf.Ticker(ticker).history(period=period, auto_adjust=True)
        if df is None or df.empty:
            return None, "No data returned (market closed, bad ticker, or rate limit)."
        df = df.reset_index()
        if "Date" not in df or "Close" not in df:
            return None, "The market feed omitted required Date or Close values."
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce", utc=True).dt.tz_localize(None)
        df["Close"] = pd.to_numeric(df["Close"], errors="coerce")
        df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=["Date", "Close"])
        df = df[df["Close"] > 0].reset_index(drop=True)
        if df.empty:
            return None, "The market feed contained no valid positive closing prices."
        return df, None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


@st.cache_data(ttl=3600, show_spinner=False)
def get_risk_free():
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


# Multi-provider data layer, used by the Market Hub.
from api import providers  # noqa: E402


@st.cache_data(ttl=300, show_spinner=False)
def get_market_data(ticker: str, alt_ticker: str, period: str, source: str, nonce: int = 0):
    """Return normalized provider data or a clearly flagged synthetic demo series."""
    return providers.fetch_best(ticker, alt_ticker, period, source)


@st.cache_data(ttl=3600, show_spinner=False)
def get_risk_free_any(nonce: int = 0):
    """Return (rate, source label, error), using FRED or Yahoo where available."""
    return providers.fetch_risk_free()


@st.cache_data(ttl=600, show_spinner=False)
def get_option_chain(ticker: str, nonce: int = 0):
    """Return the nearest-expiry Yahoo option chain when available."""
    return providers.fetch_option_chain(ticker)
