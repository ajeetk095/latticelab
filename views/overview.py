"""Overview - one screen: latest market observation, what the model says an ATM option is worth, one chart."""
from datetime import UTC, datetime

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from api import market
from utils import charts, compute, config, ui
from utils import pricing as P

SYMBOLS = ["AAPL", "MSFT", "SPY", "^GSPC"]
SRC_AUTO = "Auto (best available)"

ui.hero("LatticeLab", ui.TAGLINE)

c = st.columns([1.3, 1, 1, 0.5], vertical_alignment="bottom")
ticker = c[0].selectbox("Market symbol", SYMBOLS, key="home_ticker")
period = c[1].selectbox("History", ["1mo", "3mo", "6mo", "1y"], index=2, key="home_period")
if c[2].button("Sync live data", type="primary", width="stretch", key="home_sync", icon=":material/sync:"):
    st.session_state["home_nonce"] = st.session_state.get("home_nonce", 0) + 1
with c[3].popover("", icon=":material/tune:", help="Options"):
    auto = st.toggle("Auto-sync every 60 s", value=False, key="home_auto")
    if st.button("Reset", key="home_reset", width="stretch"):
        for key in ("home_ticker", "home_period", "home_auto", "home_nonce"):
            st.session_state.pop(key, None)
        st.rerun()


def dashboard(ticker: str, period: str) -> None:
    nonce = st.session_state.get("home_nonce", 0)
    with st.spinner(f"Loading {ticker}…"):
        result = market.get_market_data(ticker, "", period, SRC_AUTO, nonce)
        rf_live, rf_source, _ = market.get_risk_free_any(nonce)
    df = result.df
    spot = float(df["Close"].iloc[-1])
    vol = market.realised_vol(df)
    if not np.isfinite(vol) or vol <= 0:
        vol = config.DEFAULT_VOL
    rate = rf_live if rf_live is not None else config.DEFAULT_RF
    last_date = df["Date"].iloc[-1].to_pydatetime()
    age = max((datetime.now(UTC).date() - last_date.date()).days, 0)
    fetched = result.fetched_at or datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")

    if result.demo:
        ui.banner("demo", "DEMO DATA.", "Synthetic fallback series – not a market quote. Press Sync to retry the live feed.")
    elif age > 5:
        ui.banner("warn", f"Latest observation is {age} days old ({last_date:%d %b %Y}).",
                  "Free feeds can be delayed, or the market may be closed.")
    st.markdown(ui.badge("DEMO" if result.demo else f"LIVE · {result.source}", "demo" if result.demo else "live")
                + ui.badge(f"as of {last_date:%d %b %Y}") + ui.badge(f"{len(df):,} observations"), unsafe_allow_html=True)

    res = compute.analyse(spot, spot, rate, vol, 0.25, 100, "call", False)
    call, bs, g = res["price"], res["bs"], res["greeks"]
    put = P.binomial(spot, spot, rate, vol, 0.25, 100, "put")
    change = float(df["Close"].pct_change().iloc[-1]) if len(df) > 1 else 0.0

    ui.kpis([(f"{ticker} · latest close", f"{spot:,.2f}", f"{change:+.2%} latest daily move"),
             ("3-month ATM call", f"{call:,.4f}", "European · CRR · 100 steps"),
             ("3-month ATM put", f"{put:,.4f}", "European · CRR · 100 steps"),
             ("30-day volatility", f"{vol:.1%}", f"annualised · r = {rate:.2%}")])
    st.caption(f"Call delta {g['delta']:+.3f} · lattice vs Black–Scholes error {abs(call - bs):.4f} · "
               f"risk-free: {rf_source or f'{config.DEFAULT_RF:.2%} fallback'} · fetched {fetched}. "
               "Realised volatility is not market-implied volatility; model outputs are estimates, not quotes.")

    b = st.columns([1, 1, 3])
    for col, kind in ((b[0], "call"), (b[1], "put")):
        if col.button(f"Open {kind} in Price", key=f"home_run_{kind}", width="stretch", icon=":material/arrow_forward:",
                      type="primary" if kind == "call" else "secondary"):
            ui.run_in_studio(spot, vol, rate, kind)
    b[2].caption("Opens the Price studio with spot, volatility and rate pre-filled from this observation.")

    fig = charts.style(go.Figure(charts.line(df["Date"], df["Close"], ticker, fill="tozeroy")), height=300, y="Close")
    charts.show(fig, alt=f"{ticker} closing price history")


if auto:
    st.fragment(run_every=60)(dashboard)(ticker, period)
else:
    dashboard(ticker, period)

with st.expander("What is LatticeLab?"):
    st.markdown("**Lattice pricing** – European and American options with binomial and trinomial trees.  \n"
                "**Risk, explained** – Greeks, parity checks and Shapley attribution turn model outputs into evidence.  \n"
                "**Market-aware** – multi-provider data with visible timestamps and a clearly labelled synthetic fallback.")
    st.markdown("*Research objective:* implement and compare **binomial and trinomial lattice models** for European and "
                "American options, verify **put–call parity**, estimate **Delta/Vega**, simulate **dynamic delta hedging**, "
                "and price an **Asian option** – then make all of it interactive.")
with st.expander("Reference run (S₀ = K = 100, r = 5 %, σ = 20 %, T = 0.25, N = 100)"):
    ref = compute.REF
    r_call = compute.analyse(ref["S0"], ref["K"], ref["r"], ref["sigma"], ref["T"], 100, "call", False)
    par, _ = compute.parity(ref["S0"], ref["K"], ref["r"], ref["sigma"], ref["T"], 100)
    ui.kpis([("European call", f"{r_call['price']:.4f}", "CRR binomial"),
             ("European put", f"{par['put']:.4f}", "CRR binomial"),
             ("Call delta", f"{r_call['greeks']['delta']:.4f}", "finite difference"),
             ("Error vs Black–Scholes", f"{abs(r_call['price'] - r_call['bs']):.1e}", f"BS = {r_call['bs']:.4f}"),
             ("Parity residual", f"{abs(par['residual']):.0e}", "C − P − (S₀ − Ke^−rT)")])
    st.caption("This is a pricing project, not a trained ML model – there is no dataset, so accuracy/F1/RMSE do not apply. "
               "Pricing-quality metrics are shown instead.")
