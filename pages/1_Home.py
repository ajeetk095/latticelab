"""Redesigned home with live market snapshot, controls, and meaningful insights."""
from __future__ import annotations

import datetime as dt

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from api import market, providers
from utils import assistant, pricing as P, ui

ui.setup()
ui.hero(
    "LatticeLab",
    "Price European and American options, test convergence, and explain every risk in one focused workbench.",
    eyebrow="Quantitative option pricing workbench",
    tagline="Price the uncertainty. Explain the risk.",
)

controls = st.columns([1.2, 1.0, 1.0, 1.0, 1.0])
ticker = controls[0].text_input("Live market ticker", "SPY", key="home_ticker").strip().upper()
period = controls[1].selectbox("History", ["1mo", "3mo", "6mo", "1y", "2y"], index=2, key="home_period")
auto_refresh = controls[2].toggle("60-second refresh", False, key="home_auto")
refresh = controls[3].button("Refresh", use_container_width=True, key="home_refresh")
reset = controls[4].button("Reset", use_container_width=True, key="home_reset")

if reset:
    st.session_state["home_ticker"] = "SPY"
    st.session_state["home_period"] = "6mo"
    st.session_state["home_auto"] = False
    st.session_state["home_nonce"] = st.session_state.get("home_nonce", 0) + 1
    st.rerun()
if refresh:
    st.session_state["home_nonce"] = st.session_state.get("home_nonce", 0) + 1

nonce = st.session_state.get("home_nonce", 0)


@st.fragment(run_every=60 if auto_refresh else None)
def live_snapshot():
    result = market.get_market_data(ticker, ticker, period, providers.SRC_AUTO, nonce)
    df = result.df
    close = df["Close"]
    spot = float(close.iloc[-1])
    previous = float(close.iloc[-2]) if len(close) > 1 else spot
    change = spot / previous - 1
    period_change = spot / float(close.iloc[0]) - 1
    volatility = market.realised_vol(df)
    rate, rate_label, rate_error = market.get_risk_free_any(nonce)
    rate = rate if rate is not None else 0.045

    last_date = dt.datetime.strptime(str(df["Date"].iloc[-1])[:10], "%Y-%m-%d")
    age_days = (dt.datetime.now() - last_date).days

    source_kind = "demo" if result.demo else "live"
    ui.status(
        ("DEMO · synthetic data" if result.demo else f"LIVE · {result.source}")
        + f" · fetched {result.fetched_at}",
        source_kind,
    )

    metrics = st.columns(5)
    ui.kpi(metrics[0], "Latest level", f"{spot:,.2f}", f"{ticker} · {last_date:%d %b %Y}")
    ui.kpi(metrics[1], "1-day change", f"{change:+.2%}", f"{period} period {period_change:+.1%}")
    ui.kpi(metrics[2], "Realised volatility", f"{volatility:.1%}", "annualised · 30-day")
    ui.kpi(metrics[3], "Risk-free rate", f"{rate:.2%}", rate_label or "4.50% placeholder")
    ui.kpi(metrics[4], "Market observations", f"{len(df):,}", f"latest {last_date:%d %b %Y}")

    if age_days > 5 and not result.demo:
        st.markdown('<div class="warning-card"><b>Data freshness notice.</b> The latest available point is older than five days. Verify the feed before relying on the result.</div>', unsafe_allow_html=True)

    call = P.binomial(spot, spot, rate, volatility, 0.25, 100, "call", False)
    put = P.binomial(spot, spot, rate, volatility, 0.25, 100, "put", False)
    delta = P.greeks(spot, spot, rate, volatility, 0.25, 100, "call")

    ui.section("Model snapshot", "At-the-money European options · 3-month maturity · 100 lattice steps")
    snapshot = st.columns(4)
    ui.kpi(snapshot[0], "ATM call", f"{call:.4f}", "3-month · 100 steps")
    ui.kpi(snapshot[1], "ATM put", f"{put:.4f}", "3-month · 100 steps")
    ui.kpi(snapshot[2], "Call delta", f"{delta['delta']:+.4f}", "hedge ratio")
    ui.kpi(snapshot[3], "Call Vega / vol-pt", f"{delta['vega_1pct']:.4f}", "per 1 percentage point")

    ui.section("Meaningful market insight")
    direction = "positive" if change >= 0 else "negative"
    volatility_label = "higher" if volatility >= 0.25 else "moderate"
    ui.insight(
        f"<b>{ticker}</b> is at {spot:,.2f}, with a {direction} latest move of {change:+.2%}. "
        f"Annualised realised volatility is {volatility:.1%}, indicating a {volatility_label}-volatility environment. "
        f"The 3-month at-the-money call is {call:.4f}; its Delta of {delta['delta']:+.4f} means the option moves roughly {abs(delta['delta']):.2f} per one-unit move in the underlying."
    )

    left, right = st.columns([2, 1], gap="large")
    with left:
        chart_df = df.copy()
        chart_df["MA20"] = chart_df["Close"].rolling(20).mean()
        figure = go.Figure()
        figure.add_scatter(x=chart_df["Date"], y=chart_df["Close"], name="Close", line=dict(color=ui.ACCENT, width=2.5))
        figure.add_scatter(x=chart_df["Date"], y=chart_df["MA20"], name="20-day average", line=dict(color=ui.ACCENT2, width=1.5, dash="dot"))
        figure.update_layout(height=360, template="plotly_white", margin=dict(l=10, r=10, t=35, b=10), title=f"{ticker} market level")
        st.plotly_chart(figure, use_container_width=True)
    with right:
        ui.section("Quick actions")
        if st.button("Run a simulation", use_container_width=True, type="primary"):
            st.switch_page("pages/2_Live_Simulation.py")
        if st.button("Open advanced analytics", use_container_width=True):
            st.switch_page("pages/11_Analytics.py")
        if st.button("Research report", use_container_width=True):
            st.switch_page("pages/6_Research_Report.py")

    assistant.set_context("hub", {
        "name": ticker,
        "ticker": ticker,
        "source": result.source,
        "demo": bool(result.demo),
        "last": spot,
        "vol": volatility,
        "rf": rate,
        "as_of": str(last_date)[:10],
        "model": {"kind": "call", "style": "European", "K": spot, "moneyness": 1.0,
                  "years_label": "3-month", "price": call, "delta": delta["delta"],
                  "gamma": delta["gamma"], "vega_1pct": delta["vega_1pct"],
                  "sigma_used": volatility, "r_used": rate},
        "model_args": {"S0": spot, "K": spot, "r": rate, "sigma": volatility, "T": 0.25, "N": 100, "kind": "call", "american": False},
    })

live_snapshot()

ui.section("How the platform is used")
workflow = st.columns(3)
ui.card(workflow[0], "1 · Choose or fetch", "Start with a benchmark, a firm proxy, or any supported live ticker. Data provenance and freshness are always visible.")
ui.card(workflow[1], "2 · Price & compare", "Use CRR binomial and Boyle trinomial lattices, or compare with Black–Scholes.")
ui.card(workflow[2], "3 · Explain & test", "Inspect Greeks, exact Shapley attribution, convergence, hedging, and plain-language explanations.")

st.caption("Home snapshot uses live provider data when available. If a provider or ticker is unavailable, the app clearly switches to deterministic demo data.")
ui.disclaimer()
