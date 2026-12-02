"""Analyze - deeper model checks and explainability, one section at a time (only the chosen section is computed)."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from utils import charts, compute, state, ui
from utils import explain as E

ui.page_header("Analyze", "Convergence, strikes and parity, hedging, Asian options, and which input moved the price.")
scn = state.scenario_bar(show_lattice=False)
S0, K, r, sg, T, N = state.args(scn)
kind, am = scn["kind"], scn["style"] == "American"
view = ui.sections(["Convergence", "Strikes & parity", "Hedging", "Asian option", "Explain", "Model quality"], "an_view")


def convergence():
    d = compute.convergence_table(S0, K, r, sg, T, kind)
    st.markdown("**Convergence to Black–Scholes**")
    f = go.Figure()
    f.add_trace(go.Scatter(x=d["N"], y=d["Binomial"], name="Binomial", mode="lines+markers", line=dict(color=charts.ACCENT)))
    f.add_trace(go.Scatter(x=d["N"], y=d["Trinomial"], name="Trinomial", mode="lines+markers", line=dict(color=charts.ACCENT2)))
    f.add_hline(y=d["BlackScholes"][0], line_dash="dash", line_color="rgba(128,128,160,.8)", annotation_text="Black–Scholes")
    charts.style(f, height=320, legend=True, x="Tree steps N (log scale)", y="Price").update_xaxes(type="log")
    charts.show(f, alt="Binomial and trinomial prices converging to the Black–Scholes value")
    st.markdown("**Signed error vs Black–Scholes**")
    e = go.Figure()
    e.add_trace(go.Scatter(x=d["N"], y=d["Binomial error"], name="Binomial", mode="lines+markers", line=dict(color=charts.ACCENT)))
    e.add_trace(go.Scatter(x=d["N"], y=d["Trinomial error"], name="Trinomial", mode="lines+markers", line=dict(color=charts.ACCENT2)))
    charts.style(e, height=260, legend=True, x="Tree steps N (log scale)", y="Error").update_xaxes(type="log")
    charts.show(e, alt="Signed pricing error versus tree steps")
    with st.expander("Table"):
        st.dataframe(d.style.format(precision=5), width="stretch")


def strikes():
    d = compute.strike_study(S0, r, sg, T)
    st.markdown("**Price vs strike**")
    f = go.Figure()
    for col, colr, dash in (("Euro call", charts.ACCENT, None), ("Amer call", charts.ACCENT, "dot"),
                            ("Euro put", charts.ACCENT2, None), ("Amer put", charts.ACCENT2, "dot")):
        f.add_trace(go.Scatter(x=d["K"], y=d[col], name=col, mode="lines", line=dict(color=colr, dash=dash, width=2.5)))
    charts.show(charts.style(f, height=320, legend=True, x="Strike", y="Price"), alt="European and American call and put prices by strike")
    st.markdown("**Early-exercise premium (American − European put)**")
    b = go.Figure(go.Bar(x=d["K"], y=d["Early-exercise premium (put)"], marker_color=charts.WARN))
    charts.show(charts.style(b, height=240, x="Strike", y="Premium", hover="x"), alt="Early-exercise premium of the put by strike")
    pc, pa = compute.parity(S0, K, r, sg, T)
    st.markdown(f"**Put–call parity (European):** C−P = {pc['lhs']:.6f}, S₀−Ke^(−rT) = {pc['rhs']:.6f}, residual {pc['residual']:.1e} → "
                f"{'✅ holds' if pc['holds'] else '❌ violated'}.")
    st.markdown(f"**American bounds:** {pa['lower']:.4f} ≤ C−P = {pa['lhs']:.4f} ≤ {pa['upper']:.4f} → {'✅' if pa['holds'] else '❌'}")


def hedging():
    c = st.columns(3)
    steps = c[0].slider("Rebalances", 3, 100, 12, key="hg_steps")
    seed = c[1].number_input("Random seed", 0, 9999, 7, key="hg_seed")
    ncp = c[2].slider("Tree steps (pricing)", 20, 200, 50, key="hg_N")
    try:
        d, pnl, path = compute.hedge(S0, K, r, sg, T, steps, kind, int(seed), ncp)
    except ValueError as e:
        st.error(f"These inputs cannot be hedged: {e}")
        return
    ui.kpis([("Final hedged P&L", f"{pnl:+.4f}", "≈ 0 is ideal"), ("Final spot", f"{path[-1]:.2f}", f"start {S0:.2f}"),
             ("Initial option premium", f"{d['option'][0]:.4f}", f"short {kind}")])
    st.markdown("**Simulated path (risk-neutral GBM)**")
    charts.show(charts.style(go.Figure(charts.line(d["t"], d["S"], "Spot")), height=260, x="Time (years)", y="Spot"), alt="Simulated stock path")
    st.markdown("**Hedge position and portfolio value**")
    f = go.Figure()
    f.add_trace(charts.line(d["t"], d["shares"], "Shares held"))
    f.add_trace(charts.line(d["t"], d["portfolio"], "Portfolio P&L", color=charts.ACCENT2))
    charts.show(charts.style(f, height=260, legend=True, x="Time (years)"), alt="Hedge position and hedged portfolio value over time")
    with st.expander("Hedging table"):
        st.dataframe(d.style.format(precision=4), width="stretch")
    st.caption("Positive P&L means realised volatility was below the volatility used for pricing, and vice-versa; finer rebalancing "
               "shrinks the error. This replaces the placeholder table in the original notebook with a genuine simulation.")


def asian():
    npth = st.select_slider("Monte-Carlo paths", [5000, 20000, 50000, 100000], 20000, key="as_paths")
    a, eu = compute.asian(S0, K, r, sg, T, kind, npth)
    ui.kpis([("Asian (arithmetic)", f"{a['price']:.4f}", f"± {1.96 * a['stderr']:.4f} (95%)"),
             ("Geometric (exact)", f"{a['geometric']:.4f}", "closed-form control variate"),
             ("European (Black–Scholes)", f"{eu:.4f}", "same strike & maturity"),
             ("Asian discount", f"{(1 - a['price'] / eu):.0%}" if eu > 1e-12 else "n/a", "vs European")])
    st.info("Averaging reduces effective volatility, so Asian options are cheaper than their European counterparts. "
            "The original notebook value of 35.09 is not a valid Asian put price for these inputs (it exceeds the strike-discount bound); "
            "this app uses control-variate Monte Carlo instead.")


def explain():
    NX = min(N, 60)                              # exact Shapley needs 32 pricings per attribution - keep each one cheap
    st.caption(f"Exact Shapley attribution (a SHAP-style explanation for a deterministic pricing model). Uses ≤ {NX} tree steps for speed.")
    t1, t2, t3, t4, t5 = st.tabs(["Attribution", "Importance", "Sensitivity", "Correlation", "What-if"])
    with t1:
        st.markdown("**Reference scenario** – what the price is compared to:")
        rc = st.columns(5)
        ref = dict(S0=rc[0].number_input("S₀ ref", 1e-4, 1e9, 100.0, key="ex_rs"), K=rc[1].number_input("K ref", 1e-4, 1e9, 100.0, key="ex_rk"),
                   r=rc[2].number_input("r ref", 0.0, 0.25, 0.05, 0.005, key="ex_rr"),
                   sigma=rc[3].number_input("σ ref", 0.01, 1.5, 0.20, 0.01, key="ex_rv"),
                   T=rc[4].number_input("T ref", 0.05, 5.0, 0.25, 0.05, key="ex_rt"))
        phi, v0, v1 = compute.attribution(S0, K, r, sg, T, ref["S0"], ref["K"], ref["r"], ref["sigma"], ref["T"], kind, am, NX)
        names, vals = [E.LABELS[k] for k in E.INPUTS], [phi[k] for k in E.INPUTS]
        fig = go.Figure(go.Waterfall(x=["Reference price"] + names + ["Your price"], y=[v0] + vals + [0],
                                     measure=["absolute"] + ["relative"] * 5 + ["total"],
                                     increasing=dict(marker_color=charts.ACCENT2), decreasing=dict(marker_color=charts.WARN),
                                     totals=dict(marker_color=charts.ACCENT)))
        charts.style(fig, height=360, y=f"Price {v0:.3f} → {v1:.3f}", hover="x")
        charts.show(fig, alt="Waterfall of Shapley contributions from the reference price to your price")
        top = max(phi, key=lambda k: abs(phi[k]))
        st.success(f"Largest driver: **{E.LABELS[top]}** ({phi[top]:+.4f}). Contributions sum exactly to the price change ({v1 - v0:+.4f}).")
    with t2:
        imp = compute.global_importance(kind, am)
        fig = go.Figure(go.Bar(x=imp.values, y=imp.index, orientation="h", marker_color=charts.ACCENT))
        charts.show(charts.style(fig, height=280, x="mean |Shapley|", hover="y"), alt="Global importance of each input")
        st.caption("Mean absolute Shapley value over 25 random scenarios around S₀=K=100. Strike is held fixed so it shows 0.")
    with t3:
        var = st.selectbox("Vary", E.INPUTS, format_func=lambda k: E.LABELS[k], key="ex_var")
        grid, y = compute.sensitivity_curve(S0, K, r, sg, T, var, kind, am, NX)
        charts.show(charts.style(go.Figure(charts.line(grid, y, "Price")), height=280, x=E.LABELS[var], y="Price"),
                    alt=f"Option price as {E.LABELS[var]} varies")
        xs, ys, Z = compute.price_surface(S0, K, r, T, kind, am)
        st.markdown("**Price surface: spot × volatility**")
        hm = go.Figure(go.Heatmap(x=xs, y=ys * 100, z=Z, colorscale="Viridis"))
        charts.show(charts.style(hm, height=320, x="Spot", y="σ (%)", hover="closest"), alt="Heatmap of option price over spot and volatility")
    with t4:
        cm = compute.input_correlation(kind, am)
        hm = go.Figure(go.Heatmap(z=cm.values, x=list(cm.columns), y=list(cm.index), zmin=-1, zmax=1, colorscale="RdBu_r",
                                  text=np.round(cm.values, 2), texttemplate="%{text}"))
        charts.show(charts.style(hm, height=360, hover="closest"), alt="Correlation matrix of inputs and option price")
        st.caption("Correlation of inputs and option price across 300 random scenarios (K = 100).")
    with t5:
        st.caption("Change inputs and compare with the scenario above.")
        w = st.columns(4)
        wi = dict(S0=w[0].number_input("S₀", 1e-4, 1e9, float(S0 * 1.1), key="wi_s"), K=K,
                  r=w[1].number_input("r", 0.0, 0.25, float(r), 0.005, key="wi_r"),
                  sigma=w[2].number_input("σ", 0.01, 1.5, float(min(sg * 1.25, 1.5)), 0.01, key="wi_v"),
                  T=w[3].number_input("T", 0.05, 5.0, float(max(T, 0.05)), 0.05, key="wi_t"))
        f = E.price_fn(kind, am, NX)
        a_, b_ = f(S0, K, r, sg, T), f(**wi)
        ui.kpis([("Base price", f"{a_:.4f}", ""), ("What-if price", f"{b_:.4f}", ""),
                 ("Change", f"{b_ - a_:+.4f}", f"{(b_ / a_ - 1) * 100:+.1f}%" if a_ else "")])


def quality():
    d = compute.feature_ranking(S0, K, r, sg, T)
    st.markdown("**Feature ranking vs reference scenario**")
    f = go.Figure()
    for kd, colr in (("call", charts.ACCENT), ("put", charts.ACCENT2)):
        sub = d[d["Option"] == kd]
        f.add_bar(x=sub["Feature"], y=sub["|impact|"], name=kd.capitalize(), marker_color=colr)
    charts.style(f, height=280, legend=True, y="|impact|", hover="x").update_layout(barmode="group")
    charts.show(f, alt="Absolute Shapley impact of each input for calls and puts")
    errs = compute.error_study(r)
    st.markdown("**Pricing-error distribution** (150 random contracts, binomial N=100 − Black–Scholes)")
    h = go.Figure(go.Histogram(x=errs, nbinsx=30, marker_color=charts.ACCENT2))
    charts.show(charts.style(h, height=260, x="Binomial(N=100) − BS", hover="closest"), alt="Histogram of pricing errors")
    c = st.columns(2)
    ui.kpi(c[0], "Mean absolute error", f"{np.mean(np.abs(errs)):.5f}")
    ui.kpi(c[1], "Max absolute error", f"{np.max(np.abs(errs)):.5f}")


try:
    {"Convergence": convergence, "Strikes & parity": strikes, "Hedging": hedging, "Asian option": asian,
     "Explain": explain, "Model quality": quality}[view]()
except ValueError as e:
    st.error(f"These inputs cannot be priced: {e}")
