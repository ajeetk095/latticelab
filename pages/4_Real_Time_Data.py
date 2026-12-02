import math

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from api import market
from utils import pricing as P, ui

ui.hero(
    "📡 Market Data",
    "Explore current market history and price an option. If the live feed is unavailable, the page clearly labels its synthetic fallback.",
)

controls = st.columns([2, 1, 1, 1])
ticker = controls[0].text_input("Ticker", "AAPL", key="realtime_ticker").strip().upper()
period = controls[1].selectbox("History", ["1mo", "3mo", "6mo", "1y"], index=2, key="realtime_period")
auto = controls[2].toggle("Auto-refresh · 60 sec", False, key="realtime_auto")
if controls[3].button("↻ Refresh now", key="realtime_refresh", use_container_width=True):
    market.get_history.clear()
    market.get_risk_free.clear()


def body():
    df, err = market.get_history(ticker, period)
    demo = df is None or df.empty or "Close" not in df
    if demo:
        if df is not None and not df.empty:
            err = "The live feed did not contain usable closing prices."
        st.warning(f"Live data unavailable ({err or 'no usable observations'}). **Demo mode**: showing a synthetic series.")
        df = market.demo_history()

    closes = df["Close"].astype(float).replace([np.inf, -np.inf], np.nan).dropna()
    if closes.empty or not np.isfinite(closes.iloc[-1]) or closes.iloc[-1] <= 0:
        st.error("No valid market prices are available right now. Please try Refresh again later.")
        return
    spot = float(closes.iloc[-1])
    vol = market.realised_vol(df)
    if not math.isfinite(vol) or vol <= 0:
        vol = 0.20
        st.info("Not enough valid observations to estimate volatility; using a 20% educational fallback.")

    rf, rf_err = market.get_risk_free()
    if rf is None or not math.isfinite(float(rf)) or not 0 <= float(rf) < 1:
        rf = 0.045
        rf_note = "4.50% fallback"
    else:
        rf = float(rf)
        rf_note = "13-week Treasury proxy"

    kpis = st.columns(4)
    ui.kpi(kpis[0], "Last close", f"{spot:,.2f}", "SYNTHETIC DEMO" if demo else ticker)
    ui.kpi(kpis[1], "30-day realised volatility", f"{vol:.1%}", "annualised")
    ui.kpi(kpis[2], "Risk-free rate", f"{rf:.2%}", rf_note)
    ui.kpi(kpis[3], "Observations", f"{len(closes):,}")

    fig = go.Figure(go.Scatter(x=df.loc[closes.index, "Date"], y=closes, mode="lines", line=dict(color=ui.ACCENT, width=2.5)))
    fig.update_layout(height=340, margin=dict(t=25, b=20), yaxis_title="Close", xaxis_title="Date", hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Price an option on this underlying")
    controls = st.columns(3)
    default_strike = min(max(float(round(spot)), 0.01), 100000.0)
    strike = controls[0].number_input(
        "Strike",
        min_value=0.01,
        max_value=100000.0,
        value=default_strike,
        step=1.0,
        key="realtime_strike",
    )
    maturity = controls[1].slider("Maturity (years)", 0.05, 2.0, 0.25, 0.05, key="realtime_maturity")
    american = controls[2].toggle("American exercise", False, key="realtime_american")

    call = P.binomial(spot, strike, rf, vol, maturity, 150, "call", american)
    put = P.binomial(spot, strike, rf, vol, maturity, 150, "put", american)
    prices = st.columns(2)
    ui.kpi(prices[0], "Call · model estimate", f"{call:.4f}", f"σ = {vol:.1%} · r = {rf:.2%}")
    ui.kpi(prices[1], "Put · model estimate", f"{put:.4f}", "Educational estimate, not a quote")
    st.caption("Realised volatility is used as a proxy for implied volatility, so model values may differ from traded option quotes.")
    if rf_err and rf_note.endswith("fallback"):
        st.caption(f"Risk-free feed unavailable ({rf_err}); using the fallback rate.")


if auto:
    @st.fragment(run_every=60)
    def _auto_body():
        body()
    _auto_body()
else:
    body()

with st.expander("Why is this not tick-level real-time data?"):
    st.write(
        "Free endpoints can be delayed or rate-limited, and prices are cached for five minutes. "
        "Here, real-time means the latest available underlying data are passed to a deterministic pricing model."
    )
ui.disclaimer()
