"""Price studio - one scenario, three views: price & Greeks, side-by-side comparison, CSV batch."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from utils import batch, charts, compute, state, ui

ui.page_header("Price", "Value a call or put with a binomial or trinomial lattice, then see what drives the number.")
scn = state.scenario_bar()
S0, K, r, sg, T, N = state.args(scn)
am = scn["style"] == "American"
view = ui.sections(["Price & Greeks", "Compare scenarios", "Batch (CSV)"], "price_view")


def price_and_greeks():
    try:
        res = compute.analyse(S0, K, r, sg, T, N, scn["kind"], am, scn["lattice"])
    except ValueError as e:
        st.error(f"These inputs cannot be priced: {e}")
        return
    g, price = res["greeks"], res["lattice_price"]
    rel = res["rel_error"]
    ui.kpis([(f"{scn['style']} {scn['kind']} price", f"{price:.4f}", f"{scn['lattice']} lattice"),
             ("Black–Scholes (European)", f"{res['bs']:.4f}", "analytic benchmark"),
             ("Accuracy vs Black–Scholes", "n/a" if rel is None else f"{rel:.2%}",
              "American: no closed form" if rel is None else "relative error of the lattice"),
             ("Time value", f"{res['time_value']:.4f}", f"intrinsic {res['intrinsic']:.4f}")])
    if scn["lattice"] == "Trinomial":
        st.caption("Greeks and the accuracy check use the binomial lattice (the project's reference engine).")

    left, right = st.columns([1.25, 1.35])
    with left:
        with st.container(border=True):
            st.markdown("**Risk numbers (Greeks)**")
            gc = st.columns(3)
            gc[0].metric("Delta", f"{g['delta']:+.4f}", help="Price change per 1 move in the underlying; also the hedge ratio.")
            gc[1].metric("Gamma", f"{g['gamma']:.4f}", help="How fast delta itself changes.")
            gc[2].metric("Vega / vol-pt", f"{g['vega_1pct']:.4f}", help="Price change per 1 percentage-point rise in volatility.")
        with st.container(border=True):
            st.markdown("**What this means**")
            for line in res["summary"]:
                st.markdown("- " + line)
            for line in res["recommendations"]:
                st.markdown("- 💡 " + line)
    with right:
        spots, vals, pay = compute.value_curve(S0, K, r, sg, T, N, scn["kind"], am)
        fig = go.Figure()
        fig.add_trace(charts.line(spots, vals, "Option value today"))
        fig.add_trace(charts.line(spots, pay, "Payoff at expiry", color=charts.WARN, width=2, dash="dash"))
        fig.add_vline(x=S0, line_dash="dot", line_color="rgba(128,128,160,.7)", annotation_text="now")
        charts.style(fig, height=380, legend=True, x="Spot", y="Value")
        st.markdown("**Value vs spot**")
        charts.show(fig, alt="Option value today versus payoff at expiry across spot prices")


def compare():
    st.caption("Change spot and volatility for up to 4 scenarios; strike, rate and maturity come from the scenario above.")
    n = st.slider("Scenarios", 2, 4, 3, key="ms_n")
    rows = []
    for i, col in enumerate(st.columns(n)):
        with col.container(border=True):
            st.markdown(f"**Scenario {i + 1}**")
            s_ = st.number_input("Spot", 1e-4, 1e9, float(S0 * (1 + 0.05 * (i - 1))), key=f"ms_s{i}")
            v_ = st.slider("σ %", 1, 150, int(min(sg * 100 + 5 * i, 150)), key=f"ms_v{i}") / 100
        rows.append((f"Scenario {i + 1}", float(s_), float(v_)))
    try:
        d = compute.compare_scenarios(K, r, T, N, tuple(rows))
    except ValueError as e:
        st.error(f"These inputs cannot be priced: {e}")
        return
    fig = go.Figure()
    for kd, colr in (("call", charts.ACCENT), ("put", charts.ACCENT2)):
        sub = d[d["Type"] == kd]
        fig.add_bar(x=sub["Scenario"], y=sub["Price"], name=kd.capitalize(), marker_color=colr)
    charts.style(fig, height=320, legend=True, y="Price", hover="x")
    fig.update_layout(barmode="group")
    charts.show(fig, alt="Call and put prices for each scenario")
    st.dataframe(d.pivot(index="Scenario", columns="Type", values="Price").style.format(precision=4), width="stretch")


def batch_view():
    st.markdown(f"Upload a CSV with columns **S0, K, r, sigma, T** (optional: **N, kind, american**; max {batch.MAX_ROWS} rows). "
                "*r* and *sigma* as decimals (0.05 = 5 %).")
    st.download_button("Download sample CSV", batch.SAMPLE.to_csv(index=False), "sample_scenarios.csv", "text/csv",
                       icon=":material/download:")
    up = st.file_uploader("Scenarios CSV", type="csv")
    df = batch.SAMPLE
    if up is not None:
        try:
            df = pd.read_csv(up)
        except Exception:
            st.error("That file could not be read as CSV.")
            return
    else:
        st.caption("Showing the sample until you upload a file.")
    problem = batch.validate_columns(df)
    if problem:
        st.error(problem)
        return
    out = batch.price_table(df)
    bad = int((out["error"] != "").sum()) if "error" in out else 0
    if bad:
        st.warning(f"{bad} row(s) could not be priced – see the **error** column.")
    st.dataframe(out.style.format(precision=4), width="stretch")
    st.download_button("Download results", batch.safe_csv(out), "results.csv", "text/csv", icon=":material/download:")


{"Price & Greeks": price_and_greeks, "Compare scenarios": compare, "Batch (CSV)": batch_view}[view]()
