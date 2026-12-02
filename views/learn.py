"""Learn - how the model works (beginner tour with an interactive tree) and the technical documentation."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from utils import charts, ui

ui.page_header("Learn", "A beginner-friendly tour from inputs to price – no finance degree needed – plus the technical docs.")
view = ui.sections(["How the model works", "Documentation"], "ln_view")


def how_it_works():
    st.subheader("1 · The big idea")
    st.markdown("""An **option** gives you the *right* (not the obligation) to buy (**call**) or sell (**put**) a stock at a fixed **strike** price on or before a future date.
What is that right worth *today*? We can't know where the stock will go – but we can build a **tree of possible prices** and work backwards from the end.""")
    st.subheader("2 · Input → Processing → Output")
    ui.flow([("Input", "Spot S₀, strike K, rate r, volatility σ, maturity T, steps N"),
             ("Processing", "Build price tree · compute risk-neutral probability · backward induction"),
             ("Prediction", "Option price"), ("Explanation", "Greeks · Shapley attribution · checks")])
    st.subheader("3 · Step-by-step workflow")
    for i, t in enumerate([
            "**Split time** into N small steps of length Δt = T/N.",
            "**Build the tree**: each step the stock goes up by factor u = e^(σ√Δt) or down by d = 1/u (trinomial adds 'stays the same').",
            "**Compute payoffs** at expiry: max(S−K, 0) for calls, max(K−S, 0) for puts.",
            "**Risk-neutral probability** p = (e^(rΔt) − d)/(u − d) – a pricing device, not a forecast.",
            "**Roll back**: value = e^(−rΔt)·[p·V_up + (1−p)·V_down]. For American options also take max(value, immediate exercise).",
            "**Read the price** at the root, and estimate Greeks by bumping inputs slightly.",
            "**Sanity-check**: compare to Black–Scholes and put–call parity."], 1):
        st.markdown(f"{i}. {t}")
    st.subheader("4 · Try a mini tree")
    c = st.columns(3)
    S0 = c[0].number_input("S₀", 1.0, 500.0, 100.0, key="ln_s0")
    sg = c[1].slider("σ", .05, .8, .3, key="ln_sg")
    steps = c[2].slider("Steps (display)", 2, 6, 4, key="ln_steps")
    u = np.exp(sg * np.sqrt(.25 / steps))
    xs, ys, txt, ex, ey = [], [], [], [], []
    for i in range(steps + 1):
        for j in range(i + 1):
            xs.append(i)
            ys.append(i - 2 * j)
            txt.append(f"{S0 * u ** (i - 2 * j):.1f}")
            if i < steps:                                         # both children, drawn as ONE trace (None breaks the line)
                ex += [i, i + 1, None, i, i + 1, None]
                ey += [i - 2 * j, i + 1 - 2 * j, None, i - 2 * j, i - 1 - 2 * j, None]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines", line=dict(color="rgba(128,128,160,.5)"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=txt, textposition="top center", hoverinfo="skip",
                             marker=dict(size=26, color=charts.ACCENT, opacity=.3)))
    charts.style(fig, height=360, x="Step").update_yaxes(visible=False)
    charts.show(fig, alt="Recombining binomial price tree")
    st.subheader("5 · How to read the results")
    st.markdown("""| Output | Meaning |
|---|---|
| **Price** | Fair value today under the model |
| **Delta** | Price change per $1 move in the stock; also the hedge ratio |
| **Gamma** | How fast delta itself changes |
| **Vega** | Price change per 1 vol-point |
| **Parity residual** | ≈0 means the pricer is internally consistent |
| **Error vs BS** | How close the tree is to the closed-form answer |""")
    st.subheader("6 · FAQ")
    for q, a in [("Is this machine learning?", "No. It is a numerical pricing model. The 'AI' layer here is explainability (Shapley attribution), an assistant and interactive analytics."),
                 ("Why is there no accuracy score?", "There is no training data or labels. Quality is measured against Black–Scholes and no-arbitrage identities."),
                 ("Why does a bigger N help?", "More steps approximate continuous price movement better; error shrinks roughly like 1/N."),
                 ("Can I trade on these numbers?", "No – this is an educational tool."),
                 ("Why 'AI-powered'?", "Explainability, an assistant and analytics sit on top of a quantitative model; there is no trained ML model."),
                 ("Is it investment advice?", "No.")]:
        with st.expander(q):
            st.write(a)


def documentation():
    docs = ui.ROOT / "documentation"
    tabs = st.tabs(["Install & usage", "Structure", "Model details", "Data & APIs", "AI assistant", "Audit", "Troubleshooting", "Deployment"])
    with tabs[0]:
        st.code("git clone <repo-url> && cd latticelab\npython -m venv .venv && source .venv/bin/activate\n"
                "pip install -r requirements.txt\nstreamlit run app.py", "bash")
        st.write("Developer tools: `pip install -r requirements-dev.txt`, then `make test` (pytest), `make lint` (ruff), "
                 "`make run`, `make deck` (rebuild the presentation: `python ppt/build_ppt.py`).")
    with tabs[1]:
        st.code("app.py              router, navigation, theme, sidebar assistant\n"
                "views/              8 pages: overview, price, markets, analyze, ask, learn, research, about\n"
                "utils/pricing.py    trees, Greeks, hedging, Asian, Shapley (pure NumPy/SciPy, validated inputs)\n"
                "utils/compute.py    cached analytics used by the views (st.cache_data)\n"
                "utils/state.py      shared scenario + the single input bar\n"
                "utils/explain.py    interpretation, attribution, sensitivity, rules knowledge base\n"
                "utils/assistant.py  AI provider chain (OpenRouter -> NVIDIA -> [llm]) + offline rules engine\n"
                "utils/batch.py      CSV batch pricing with row-level validation\n"
                "utils/ui.py         design-system helpers; assets/theme.css is the one stylesheet\n"
                "utils/charts.py     one Plotly look for all charts\n"
                "utils/cache.py      TTL cache that never keeps failures for long\n"
                "api/providers.py    connectors: Yahoo, Alpaca, Polygon, Twelve Data, FRED, option chains\n"
                "api/market.py       cached, Streamlit-free market-data facade\n"
                "data/               markets_registry.csv (30 exchanges + 70 brokers), sample_scenarios.csv\n"
                "ppt/ reports/ documentation/   deck generator, report PDF, brief, original notebook, deployment guide\n"
                "tests/              pytest suite (engine, providers, registry, assistant, batch, cache, UI smoke tests)", "text")
    with tabs[2]:
        st.markdown("""- **CRR binomial**: u=e^{σ√Δt}, d=1/u, p=(e^{rΔt}−d)/(u−d). Vectorised backward induction (O(N²), NumPy).
- **Boyle trinomial**: u=e^{σ√(2Δt)}, probabilities from Boyle (1986).
- **Greeks**: central-difference Delta/Gamma (h = 1 % S₀); Vega with +5 vol-point bump (notebook convention) and per-1-point scaling.
- **Hedging**: short option, hold Δ shares, cash accrues e^{rΔt}, re-hedge each step; terminal P&L reported.
- **Asian**: arithmetic-average MC (seeded) with geometric-Asian (Kemna–Vorst) control variate.
- **Explainability**: exact Shapley values over 5 inputs (32 coalitions).
- **Metrics**: error vs Black–Scholes, parity residual, American−European premium. No ML metrics: there is no dataset.
- **Input validation**: the engine rejects impossible requests (σ ≤ 0, N > 5000, or a risk-neutral probability outside [0, 1]) with a clear message instead of returning garbage.""")
    with tabs[3]:
        st.markdown("""**Market data** – `api/providers.py`: Yahoo Finance (free, no key), Alpaca, Polygon, Twelve Data, FRED (risk-free rate) and Yahoo option chains.
*Auto* tries your keyed providers, then Yahoo, then a clearly flagged Demo series. Successful fetches are cached 5 minutes; failures and demo fallbacks only 20 seconds.

**Markets registry** – `data/markets_registry.csv` drives the Segment → Country → Market/Firm lists (30 exchanges + 70 brokerage firms). Edit the CSV to add or re-map entries.

**Keys** – read from `.streamlit/secrets.toml` or environment variables (`utils/config.py`) and never displayed or logged. Optional `[smtp]` (host, port, user, password) enables the contact form.""")
    with tabs[4]:
        st.markdown("""`utils/assistant.py`, in the sidebar of every page and on the **Ask** page. **Offline guide mode** by default.
Add `[openrouter]`, `[nvidia]` and/or `[llm]` keys to enable **AI mode**: providers are tried in that order and a failing one
(rate limit, quota, outage) is skipped for 60 seconds. It only sees a compact context (page, market, inputs, outputs), declines investment
advice, and silently falls back to the offline guide if every provider fails.""")
    with tabs[5]:
        st.markdown("""Issues found in the submitted notebook/report and how this app handles them:
1. `trinomial_tree_european` returned 3.81 for the ATM call (expected ≈ 4.61) → replaced by a verified Boyle implementation (4.610 at N=100).
2. Asian put = 35.09 is outside no-arbitrage bounds → replaced by control-variate Monte Carlo (~2.02).
3. The delta-hedging table was synthetic → replaced by a real simulation.
4. Several numbers quoted in the report (Q8/Q10/Q15/Q16/Q23) disagree with the notebook outputs → app uses recomputed values.
5. Vega was reported per 1.00 vol; the app also gives per-vol-point.

**Preserved unchanged:** CRR binomial pricer and American early-exercise logic – outputs match the original exactly (4.605026 / 3.362806).

The v1.2 engineering audit (performance, UX, security) is in `docs/AUDIT.md`.""")
    with tabs[6]:
        st.markdown("- *Live data unavailable* → network/rate limit; demo mode is used automatically (retry in ~20 s or press **Fetch fresh data**).\n"
                    "- *Slow inputs* → lower N (the engine is O(N²)) or switch off American exercise.\n"
                    "- *PDF viewer blank* → browser blocked data-URI iframes; use Downloads.\n"
                    "- *Port busy* → `streamlit run app.py --server.port 8502`.\n"
                    "- *'risk-neutral probability outside [0, 1]'* → raise N or σ, or lower r.")
    with tabs[7]:
        p = docs / "deployment.md"
        st.markdown(p.read_text(encoding="utf-8") if p.exists() else "See documentation/deployment.md")


{"How the model works": how_it_works, "Documentation": documentation}[view]()
