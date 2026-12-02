"""LatticeLab home: live, timestamped market context and model-derived results."""
from datetime import datetime, timezone

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from api import market
from utils import assistant, explain as E, pricing as P, ui

ui.hero("🌳 LatticeLab", "See the market. Price the possibility. Understand every risk.",
        '<p style="font-size:.92rem;opacity:.86">Explainable option pricing for markets that never stand still.</p>')

c = st.columns([1.2, 1, 1, 1])
ticker = c[0].selectbox("Market symbol", ["AAPL", "MSFT", "SPY", "^GSPC"], key="home_ticker")
period = c[1].selectbox("History", ["1mo", "3mo", "6mo", "1y"], index=2, key="home_period")
auto = c[2].toggle("Auto-sync · 60 sec", value=False, key="home_auto")
if c[3].button("↻ Sync live data", type="primary", use_container_width=True, key="home_sync"):
    st.session_state["home_nonce"] = st.session_state.get("home_nonce", 0) + 1
    market.get_market_data.clear()
    market.get_history.clear()
if st.button("Reset dashboard", key="home_reset"):
    for key in ("home_ticker", "home_period", "home_auto", "home_nonce", "home_last_sync"):
        st.session_state.pop(key, None)
    st.rerun()


def dashboard():
    nonce = st.session_state.get("home_nonce", 0)
    with st.spinner(f"Loading {ticker} market history and calculating option results…"):
        result = market.get_market_data(ticker, "", period, "Auto (best available)", nonce)
    df = result.df
    spot = float(df["Close"].iloc[-1])
    vol = market.realised_vol(df)
    if not np.isfinite(vol) or vol <= 0:
        vol = 0.20
    rf_live, rf_source, _ = market.get_risk_free_any(nonce)
    rate = rf_live if rf_live is not None else 0.045
    last_date = df["Date"].iloc[-1]
    try:
        last_date = last_date.to_pydatetime()
    except AttributeError:
        pass
    age = max((datetime.now(timezone.utc).date() - last_date.date()).days, 0)
    fetched = result.fetched_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    st.session_state["home_last_sync"] = fetched
    if result.demo:
        ui.banner("demo", "DEMO DATA", "Synthetic fallback data is displayed; it is not a live market quote.")
    elif age > 5:
        ui.banner("warn", f"Latest market observation: {last_date:%d %b %Y} ({age} calendar days ago).",
                  "Free market feeds may be delayed or closed for holidays.")
    else:
        ui.banner("live", f"Market data for {ticker} · as of {last_date:%d %b %Y}.",
                  f"Fetched {fetched} · {result.source}. Free feeds can be delayed.")

    call = P.binomial(spot, spot, rate, vol, .25, 100, "call")
    put = P.binomial(spot, spot, rate, vol, .25, 100, "put")
    greeks = P.greeks(spot, spot, rate, vol, .25, 100, "call")
    bs = P.black_scholes(spot, spot, rate, vol, .25, "call")
    change = float(df["Close"].pct_change().iloc[-1]) if len(df) > 1 else 0.0

    st.subheader("Market pulse · model-implied 3-month ATM options")
    k = st.columns(5)
    ui.kpi(k[0], f"{ticker} · latest close", f"{spot:,.2f}", f"{change:+.2%} latest daily move")
    ui.kpi(k[1], "ATM call · lattice", f"{call:,.4f}", "European · CRR · 100 steps")
    ui.kpi(k[2], "ATM put · lattice", f"{put:,.4f}", "European · CRR · 100 steps")
    ui.kpi(k[3], "30-day realised volatility", f"{vol:.1%}", "annualised historical estimate")
    ui.kpi(k[4], "Call delta", f"{greeks['delta']:+.3f}", f"Black–Scholes check: {abs(call-bs):.4f} absolute error")

    insight = (f"The reference ATM call is valued at **{call:,.4f}** and the put at **{put:,.4f}** using the {result.source}"
               f" {ticker} close. The model uses **{vol:.1%} realised volatility** and a **{rate:.2%}** risk-free proxy;"
               " realised volatility is not the same as market-implied volatility.")
    st.markdown(f"<div class='insight-card'><span class='eyebrow'>MODEL INSIGHT</span><br>{insight}</div>", unsafe_allow_html=True)

    b = st.columns([1, 1, 2])
    for col, kind, value in ((b[0], "call", call), (b[1], "put", put)):
        if col.button(f"Run {kind} simulation · {value:,.4f}", type="primary", use_container_width=True,
                      key=f"home_run_{kind}"):
            st.session_state["sim_S0"] = float(spot)
            st.session_state["sim_K"] = float(spot)
            st.session_state["sim_r"] = float(rate * 100)
            st.session_state["sim_sg"] = float(vol * 100)
            st.session_state["sim_T"] = 0.25
            st.session_state["sim_N"] = 100
            st.session_state["home_option_kind"] = kind
            st.switch_page("pages/2_Live_Simulation.py")
    b[2].caption("Each simulation opens the full model studio with spot, volatility and rate pre-filled from this observation. "
                 "The quoted model outputs are educational estimates, not executable market prices.")

    fig = go.Figure(go.Scatter(x=df["Date"], y=df["Close"], mode="lines", name=ticker,
                               line=dict(color=ui.ACCENT, width=3), fill="tozeroy",
                               fillcolor="rgba(108,92,231,.10)"))
    fig.update_layout(title=f"{ticker} · observed close history", height=330, margin=dict(t=45, b=10),
                      xaxis_title="Observation date", yaxis_title="Close", hovermode="x unified")
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Data status: {'synthetic demo series' if result.demo else result.source} · "
               f"{len(df):,} observations · latest observation {last_date:%Y-%m-%d} · fetched {fetched}. "
               f"Risk-free source: {rf_source or '4.50% fallback'}.")


if auto:
    @st.fragment(run_every=60)
    def _auto_dashboard():
        dashboard()
    _auto_dashboard()
else:
    dashboard()

st.divider()
st.subheader("Built for transparent quantitative research")
cols = st.columns(3)
ui.card(cols[0], "🌳 Lattice pricing", "European and American options using binomial and trinomial trees.")
ui.card(cols[1], "🧭 Risk, explained", "Greeks, parity checks and Shapley attribution turn model outputs into interpretable evidence.")
ui.card(cols[2], "🌐 Market-aware", "Live-capable multi-provider data with visible timestamps and clearly labelled synthetic fallback.")
with st.expander("Research objective"):
    st.markdown("Implement and compare **binomial and trinomial lattice models** for European and American options, verify **put–call parity**, estimate **Delta/Vega**, simulate **dynamic delta hedging**, and price an **Asian option** — then make all of it interactive.")
ui.disclaimer()
