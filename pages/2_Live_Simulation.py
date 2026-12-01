"""Live simulation, market data, explainability, and market-hub controls in one workbench."""
from __future__ import annotations

import re
import time

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from api import market, providers
from utils import assistant, config, explain as E, pricing as P, ui

ui.hero(
    "Live Simulation",
    "Fetch market data, configure a lattice, compare scenarios, and explain the result in one page.",
    eyebrow="Unified simulation workspace",
    tagline="Manual inputs · Batch upload · Market hub · Explainability",
)

controls = st.columns([1.3, 1.0, 1.0, 1.0, 1.0])
ticker = controls[0].text_input("Ticker", st.session_state.get("simulation_ticker", "SPY"), key="simulation_ticker").strip().upper()
period = controls[1].selectbox("History", ["1mo", "3mo", "6mo", "1y", "2y"], index=2, key="simulation_period")
auto_refresh = controls[2].toggle("60-second refresh", False, key="simulation_auto")
refresh = controls[3].button("Refresh", use_container_width=True, key="simulation_refresh")
reset = controls[4].button("Reset", use_container_width=True, key="simulation_reset")

if reset:
    st.session_state["simulation_ticker"] = "SPY"
    st.session_state["simulation_period"] = "6mo"
    st.session_state["simulation_auto"] = False
    st.session_state["simulation_nonce"] = st.session_state.get("simulation_nonce", 0) + 1
    st.rerun()
if refresh:
    st.session_state["simulation_nonce"] = st.session_state.get("simulation_nonce", 0) + 1
nonce = st.session_state.get("simulation_nonce", 0)


@st.fragment(run_every=60 if auto_refresh else None)
def simulation_workspace():
    if ticker and not re.fullmatch(r"[A-Z0-Z0^.\-=]{1,20}", ticker):
        st.error("Ticker may contain letters, digits, ^ . - =, up to 20 characters.")
        st.stop()

    result = market.get_market_data(ticker, ticker, period, providers.SRC_AUTO, nonce)
    df = result.df
    spot = float(df["Close"].iloc[-1])
    volatility = market.realised_vol(df)
    rate, rate_label, rate_error = market.get_risk_free_any(nonce)
    rate = rate if rate is not None else 0.045
    last_date = pd.Timestamp(df["Date"].iloc[-1])

    ui.status(
        ("DEMO · synthetic data" if result.demo else f"LIVE · {result.source}")
        + f" · fetched {result.fetched_at}",
        "demo" if result.demo else "live",
    )

    tabs = st.tabs(["Model simulation", "Live market data", "CSV batch", "Multi-scenario", "Explainability", "Option chain"])

    with tabs[0]:
        ui.section("Configure the lattice")
        controls_a = st.columns([1, 1, 1, 1, 1])
        kind = controls_a[0].radio("Option type", ["call", "put"], horizontal=True, key="sim_kind")
        style = controls_a[1].radio("Exercise", ["European", "American"], horizontal=True, key="sim_style")
        lattice = controls_a[2].radio("Lattice", ["Binomial", "Trinomial"], horizontal=True, key="sim_lattice")
        strike_pct = controls_a[3].slider("Strike % of spot", 70, 130, 100, key="sim_strike_pct")
        T = controls_a[4].slider("Maturity (years)", 0.05, 2.0, 0.25, 0.05, key="sim_maturity")

        controls_b = st.columns([1, 1, 1, 1])
        S0 = controls_b[0].number_input("Spot / level", 1e-4, 1e9, spot, step=max(spot / 1000, 1e-4), format="%.4f", key="sim_spot")
        K = controls_b[1].number_input("Strike", 1e-4, 1e9, round(S0 * strike_pct / 100, 4), step=max(S0 / 1000, 1e-4), format="%.4f", key="sim_strike")
        sigma = controls_b[2].slider("Volatility (%)", 1.0, 150.0, min(max(volatility * 100, 1), 150), 1.0, key="sim_volatility") / 100
        N = controls_b[3].slider("Tree steps", 10, 400, 100, 10, key="sim_steps")

        am = style == "American"
        engine = P.binomial if lattice == "Binomial" else P.trinomial
        try:
            price = engine(S0, K, rate, sigma, T, N, kind, am)
            result_i = E.interpret(S0, K, rate, sigma, T, N, kind, am)
        except Exception as exc:
            st.error(f"The model could not price this combination ({type(exc).__name__}). Try fewer steps or different inputs.")
            st.stop()

        greeks = result_i["greeks"]
        metrics = st.columns(5)
        ui.kpi(metrics[0], f"{style} {kind}", f"{price:.4f}", lattice)
        ui.kpi(metrics[1], "Black–Scholes", f"{result_i['bs']:.4f}", "European benchmark")
        ui.kpi(metrics[2], "Delta", f"{greeks['delta']:+.4f}", "per underlying-unit move")
        ui.kpi(metrics[3], "Gamma", f"{greeks['gamma']:.4f}", "delta sensitivity")
        ui.kpi(metrics[4], "Vega / vol-point", f"{greeks['vega_1pct']:.4f}", "per 1 percentage point")

        st.markdown("#### Plain-language interpretation")
        for line in result_i["summary"]:
            ui.insight(line)
        for line in result_i["recommendations"]:
            st.markdown(f'<div class="warning-card">{line}</div>', unsafe_allow_html=True)

        spots = np.linspace(0.5 * S0, 1.5 * S0, 60)
        values = [P.binomial(s, K, rate, sigma, T, min(N, 100), kind, am) for s in spots]
        payoff = np.maximum(spots - K, 0) if kind == "call" else np.maximum(K - spots, 0)
        fig = go.Figure()
        fig.add_scatter(x=spots, y=values, name="Option value", line=dict(color=ui.ACCENT, width=3))
        fig.add_scatter(x=spots, y=payoff, name="Expiry payoff", line=dict(color=ui.WARN, dash="dash", width=2))
        fig.add_vline(x=S0, line_dash="dot", annotation_text="Current level")
        fig.update_layout(template="plotly_white", height=390, margin=dict(l=10, r=10, t=50, b=10), title="Option value versus underlying level")
        st.plotly_chart(fig, use_container_width=True)

        ladder = []
        for pct in (90, 95, 100, 105, 110):
            kk = round(S0 * pct / 100, 4)
            ladder.append({"Strike": kk, "% of spot": pct,
                           "Call": P.binomial(S0, kk, rate, sigma, T, min(N, 150), "call", am),
                           "Put": P.binomial(S0, kk, rate, sigma, T, min(N, 150), "put", am),
                           "Call (BS)": P.black_scholes(S0, kk, rate, sigma, T, "call")})
        ladder_df = pd.DataFrame(ladder)
        st.dataframe(ladder_df.style.format(precision=4), use_container_width=True)
        st.download_button("Download ladder", ladder_df.to_csv(index=False), f"{ticker}_option_ladder.csv", "text/csv")

        st.session_state["_last_inputs"] = {"S0": S0, "K": K, "r": rate, "sigma": sigma, "T": T, "N": N}
        assistant.set_context("hub", {
            "name": ticker,
            "ticker": ticker,
            "source": result.source,
            "demo": bool(result.demo),
            "last": spot,
            "vol": volatility,
            "rf": rate,
            "as_of": str(last_date)[:10],
            "model": {"kind": kind, "style": style, "K": K, "moneyness": K / S0,
                      "years_label": f"{T:.2f}-year", "price": price, "bs": result_i["bs"],
                      "intrinsic": result_i["intrinsic"], "time_value": result_i["time_value"],
                      "delta": greeks["delta"], "gamma": greeks["gamma"],
                      "vega_1pct": greeks["vega_1pct"], "sigma_used": sigma, "r_used": rate},
            "model_args": {"S0": S0, "K": K, "r": rate, "sigma": sigma, "T": T, "N": N, "kind": kind, "american": am},
        })

    with tabs[1]:
        chart_df = df.copy()
        chart_df["MA20"] = chart_df["Close"].rolling(20).mean()
        chart_df["rv30"] = np.log(chart_df["Close"]).diff().rolling(30).std() * np.sqrt(252)
        fig = go.Figure()
        fig.add_scatter(x=chart_df["Date"], y=chart_df["Close"], name="Close", line=dict(color=ui.ACCENT, width=2.5))
        fig.add_scatter(x=chart_df["Date"], y=chart_df["MA20"], name="20-day average", line=dict(color=ui.ACCENT2, width=1.5, dash="dot"))
        fig.update_layout(template="plotly_white", height=380, title=f"{ticker} market history", margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig, use_container_width=True)
        fig2 = go.Figure(go.Scatter(x=chart_df["Date"], y=chart_df["rv30"] * 100, fill="tozeroy", line=dict(color=ui.WARN)))
        fig2.update_layout(template="plotly_white", height=260, title="Rolling 30-day realised volatility (%)", yaxis_title="% p.a.", margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig2, use_container_width=True)
        st.caption(f"Data timestamp: fetched {result.fetched_at} · latest bar {last_date:%Y-%m-%d} · source {result.source}")

    with tabs[2]:
        st.markdown("Upload a CSV with `S0, K, r, sigma, T`; optional `N, kind, american`.")
        sample = pd.DataFrame({"S0": [100, 100, 180], "K": [95, 105, 182], "r": [0.05, 0.05, 0.02],
                               "sigma": [0.20, 0.20, 0.25], "T": [0.25, 0.25, 0.50],
                               "N": [100, 100, 100], "kind": ["call", "put", "put"], "american": [False, True, False]})
        st.download_button("Download sample CSV", sample.to_csv(index=False), "latticelab_sample.csv", "text/csv")
        uploaded = st.file_uploader("Scenario CSV", type="csv")
        batch = pd.read_csv(uploaded) if uploaded else sample
        missing = {"S0", "K", "r", "sigma", "T"} - set(batch.columns)
        if missing:
            st.error("Missing columns: " + ", ".join(sorted(missing)))
        elif len(batch) > 500:
            st.error("Maximum 500 scenarios are allowed.")
        else:
            out = []
            for _, row in batch.iterrows():
                try:
                    row_kind = str(row.get("kind", "call")).lower()
                    row_am = str(row.get("american", False)).lower() in ("true", "1", "yes")
                    row_n = int(row.get("N", 100))
                    price = P.binomial(row.S0, row.K, row.r, row.sigma, row.T, row_n, row_kind, row_am)
                    greeks = P.greeks(row.S0, row.K, row.r, row.sigma, row.T, row_n, row_kind, row_am)
                    out.append({**row.to_dict(), "price": price, "delta": greeks["delta"], "vega_1pct": greeks["vega_1pct"]})
                except Exception as exc:
                    out.append({**row.to_dict(), "price": np.nan, "error": type(exc).__name__})
            output = pd.DataFrame(out)
            st.dataframe(output.style.format(precision=4, na_rep="—"), use_container_width=True)
            st.download_button("Download results", output.to_csv(index=False), "latticelab_results.csv", "text/csv")

    with tabs[3]:
        st.markdown("Compare up to four spot and volatility scenarios.")
        scenario_count = st.slider("Scenario count", 2, 4, 3)
        scenario_columns = st.columns(scenario_count)
        rows = []
        for index, column in enumerate(scenario_columns):
            with column:
                scenario_spot = column.number_input("Spot", 1.0, 10000.0, float(spot * (1 + 0.05 * (index - 1))), key=f"home_scenario_spot_{index}")
                scenario_vol = column.slider("Volatility %", 1, 120, int(max(volatility * 100, 20)) + 5 * index, key=f"home_scenario_vol_{index}") / 100
                rows.append((f"Scenario {index + 1}", scenario_spot, scenario_vol))
        comparison = []
        for name, scenario_spot, scenario_vol in rows:
            for row_kind in ("call", "put"):
                comparison.append({"Scenario": name, "Type": row_kind,
                                   "Price": P.binomial(scenario_spot, spot, rate, scenario_vol, 0.25, 100, row_kind, False)})
        comparison_df = pd.DataFrame(comparison)
        fig = px.bar(comparison_df, x="Scenario", y="Price", color="Type", barmode="group", color_discrete_sequence=ui.PALETTE)
        fig.update_layout(template="plotly_white", height=380)
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(comparison_df.pivot(index="Scenario", columns="Type", values="Price").style.format(precision=4), use_container_width=True)

    with tabs[4]:
        ui.section("Exact Shapley attribution", "Deterministic feature contributions for the spot, strike, rate, volatility, and maturity")
        ex = st.columns(2)
        kind_x = ex[0].radio("Type", ["call", "put"], horizontal=True, key="ex_kind")
        am_x = ex[1].toggle("American exercise", False, key="ex_american")
        base = {"S0": spot, "K": spot, "r": rate, "sigma": volatility, "T": 0.25}
        reference = {"S0": 100.0, "K": 100.0, "r": 0.05, "sigma": 0.20, "T": 0.25}
        phi, base_price, comparison_price = E.attribution(base, reference, kind_x, am_x, 60)
        names = [E.LABELS[k] for k in E.INPUTS]
        values = [phi[k] for k in E.INPUTS]
        fig = go.Figure(go.Waterfall(x=["Reference"] + names + ["Current"], y=[base_price] + values + [0],
                                     measure=["absolute"] + ["relative"] * 5 + ["total"],
                                     increasing=dict(marker_color=ui.ACCENT2), decreasing=dict(marker_color=ui.WARN),
                                     totals=dict(marker_color=ui.ACCENT)))
        fig.update_layout(template="plotly_white", height=420, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
        top = max(phi, key=lambda key: abs(phi[key]))
        ui.insight(f"The largest driver is <b>{E.LABELS[top]}</b> with a contribution of {phi[top]:+.4f}. Contributions sum exactly to the price change.")

        var = st.selectbox("Sensitivity variable", list(E.INPUTS), format_func=lambda key: E.LABELS[key])
        ranges = {"S0": (0.6 * spot, 1.4 * spot), "K": (0.6 * spot, 1.4 * spot),
                  "r": (0.0, 0.15), "sigma": (0.05, 1.0), "T": (0.05, 2.0)}
        grid = np.linspace(ranges[var][0], ranges[var][1], 45)
        sensitivity = E.sensitivity(base, var, grid, kind_x, am_x, 60)
        fig = px.line(x=grid, y=sensitivity, labels={"x": E.LABELS[var], "y": "Option price"}, color_discrete_sequence=[ui.ACCENT])
        fig.update_layout(template="plotly_white", height=350)
        st.plotly_chart(fig, use_container_width=True)

    with tabs[5]:
        st.markdown("View a live traded option chain from Yahoo Finance. Market quotes may be delayed or unavailable outside trading hours.")
        if st.toggle("Load option chain", key="simulation_chain_toggle"):
            chain, error = market.get_option_chain(ticker, nonce)
            if chain is None:
                st.warning(f"No option chain is available for {ticker}: {error}")
            else:
                st.caption(f"Nearest usable expiry: {chain['expiry']}")
                for side_name, option_kind in (("calls", "call"), ("puts", "put")):
                    chain_df = chain[side_name]
                    if chain_df is None or chain_df.empty:
                        continue
                    near = chain_df.iloc[np.argsort((chain_df["strike"] - spot).abs().to_numpy())[:8]].sort_values("strike")
                    rows = []
                    for _, quote in near.iterrows():
                        rows.append({"Strike": quote["strike"], "Bid": quote.get("bid", np.nan),
                                     "Ask": quote.get("ask", np.nan), "Last": quote.get("lastPrice", np.nan),
                                     "Volume": quote.get("volume"), "Open interest": quote.get("openInterest")})
                    st.markdown(f"**{side_name.capitalize()}**")
                    st.dataframe(pd.DataFrame(rows).style.format(precision=4, na_rep="—"), use_container_width=True)

simulation_workspace()
ui.disclaimer()
