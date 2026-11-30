"""Market Hub - pick a market / firm, pull live (or demo) data, and simulate it on the LatticeLab pricing model.

Flow:  Segment -> Country -> Market/Firm -> Data source -> data + volatility + rate -> pricing model -> explanation.
All widget keys start with ``hub_`` so one callback can reset the whole page.
"""
import re
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from api import market, providers
from utils import assistant, config, explain as E, pricing as P, registry as R, ui

ui.hero("🌍 Market Hub",
        "Choose an exchange or brokerage, pull live market data, and run it through the option-pricing model - "
        "with a plain-English explanation of every number.")

# ------------------------------------------------------------------------------------------- callbacks
def _pop(*keys):
    for k in keys:
        st.session_state.pop(k, None)


def _on_segment():
    _pop("hub_country", "hub_entity", "hub_ticker")


def _on_country():
    _pop("hub_entity", "hub_ticker")


def _on_entity():
    _pop("hub_ticker")


def _bump():
    st.session_state["hub_nonce"] = st.session_state.get("hub_nonce", 0) + 1


def _fresh():
    """Throttled refresh: free feeds rate-limit (e.g. Polygon free = 5 calls/min), so ignore clicks within 10 s."""
    now = time.time()
    if now - st.session_state.get("hub_last_fresh", 0) < 10:
        st.session_state["hub_throttled"] = True
        return
    st.session_state["hub_last_fresh"] = now
    _bump()


def _reset_all():
    for k in [k for k in st.session_state.keys() if str(k).startswith("hub_") and k != "hub_nonce"]:
        del st.session_state[k]
    _bump()


# ------------------------------------------------------------------------------------------- 1) selection
reg = R.load()
ui.section("1 · Choose what to analyse", "Segment → Country → Market or firm. Each list narrows the next.")
top = st.columns([1.1, 1.1, 2.3])
segment = top[0].selectbox("Segment", list(R.SEGMENTS), key="hub_segment", on_change=_on_segment,
                           help="Exchanges are the marketplaces; brokerage firms are the companies that give you access to them.")
country_opts = ["All countries"] + R.countries(reg, segment)
if st.session_state.get("hub_country") not in country_opts:
    _pop("hub_country")
country = top[1].selectbox("Country", country_opts, key="hub_country", on_change=_on_country)

sub = R.filter_entities(reg, segment, country)
if sub.empty:
    st.warning("No entries match this filter. Press **Reset**.")
    st.button("♻️ Reset", on_click=_reset_all)
    st.stop()
records = sub.to_dict("records")
labels = {int(r["id"]): R.label(r) for r in records}
ids = list(labels)
if st.session_state.get("hub_entity") not in ids:
    _pop("hub_entity")
eid = top[2].selectbox("Market / firm (type to search)", ids, key="hub_entity", format_func=labels.get,
                       on_change=_on_entity, help=f"{len(ids)} match(es) out of {len(reg)} registry entries.")
row = R.get(reg, eid)

ui.section("2 · Data settings")
c = st.columns([1.3, 0.9, 1.5, 0.9, 0.8])
source = c[0].selectbox("Data source", providers.SOURCES, key="hub_source",
                        help="Auto tries your keyed providers first (if configured), then free Yahoo Finance, then Demo.")
period = c[1].selectbox("History", ["1mo", "3mo", "6mo", "1y", "2y"], index=2, key="hub_period")
default_ticker = row["ticker"]
override = c[2].text_input("Ticker override (optional)", key="hub_ticker", max_chars=20,
                           placeholder=default_ticker or "e.g. AAPL, ^GSPC, GC=F",
                           help="Yahoo-style symbol. Leave empty to use the market's mapped benchmark.")
c[3].markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
c[3].button("🔄 Fetch fresh data", on_click=_fresh, type="primary", use_container_width=True,
            help="Bypass the 5-minute cache and pull new prices.")
c[4].markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
c[4].button("♻️ Reset", on_click=_reset_all, use_container_width=True, help="Clear every selection on this page.")

override = (override or "").strip().upper()
if override and not re.fullmatch(r"[A-Z0-9^.\-=]{1,20}", override):
    st.error("Ticker may contain only letters, digits and ^ . - = (max 20 characters).")
    st.stop()
ticker = override or default_ticker
alt = row["alt_ticker"] if ticker == default_ticker else ""

stat = config.status()
with st.expander("🔌 Data connectors & API keys - status only (keys are never displayed)"):
    st.markdown(" ".join(ui.badge(("✓ " if stat[p] else "✗ ") + config.LABELS[p], "ok" if stat[p] else "off") for p in stat),
                unsafe_allow_html=True)
    st.markdown("Add keys to **`.streamlit/secrets.toml`** (local) or your host's secrets / environment variables, then restart. "
                "Template: `streamlit_config/secrets.toml.example`. Yahoo Finance needs no key.")
    if row["broker_api"]:
        st.info(f"{row['name']} offers an official API ({row['broker_api']}). It needs your own account and credentials and is "
                f"not bundled; add a connector function in `api/providers.py` and register it in `CONNECTORS`." if row["connector"] != "alpaca"
                else "Alpaca's market-data API is built in: configure `[alpaca]` and choose **Alpaca** or **Auto**.")

# ------------------------------------------------------------------------------------------- 2) data
if st.session_state.pop("hub_throttled", False):
    st.info("Data was refreshed a moment ago - please wait a few seconds before fetching again (protects free API rate limits).")
nonce = st.session_state.get("hub_nonce", 0)
with st.spinner("Fetching market data…"):
    res = market.get_market_data(ticker, alt, period, source, nonce)
    if source == providers.SRC_DEMO:
        rf_live, rf_label, rf_err = None, "", None
    else:
        rf_live, rf_label, rf_err = market.get_risk_free_any(nonce)
df = res.df
spot = float(df["Close"].iloc[-1])
vol = market.realised_vol(df)
vol_ok = bool(np.isfinite(vol) and vol > 0)
if not vol_ok:
    vol = 0.20
rf = rf_live if rf_live is not None else 0.045
last_date = pd.Timestamp(df["Date"].iloc[-1])
age_days = (pd.Timestamp.today().normalize() - last_date.normalize()).days

ui.entity_card(row, [ui.badge("DEMO DATA" if res.demo else f"LIVE · {res.source}", "demo" if res.demo else "live")])
if res.demo:
    ui.banner("demo", "Demo mode.", "These prices are synthetic (deterministic, seeded by the ticker). They are NOT real market data - "
              "see 'Why am I seeing this?' below.")
elif age_days > 5:
    ui.banner("warn", f"Latest data point is {age_days} days old.", "The market may be closed, on holiday, or the feed is delayed.")
else:
    ui.banner("live", "Live data.", f"{res.ticker} from {res.source}, as of {last_date:%Y-%m-%d}. Free feeds can be delayed; verify before relying on it.")
if res.demo or res.errors:
    with st.expander("Why am I seeing this? (connection details)", expanded=res.demo):
        if not (ticker or alt):
            st.write("No ticker is mapped for this market. Type one in **Ticker override**, or keep Demo mode.")
        for e in res.errors:
            st.markdown(f"- {e}")
        if res.demo and not res.errors and source == providers.SRC_DEMO:
            st.write("You selected Demo (offline).")
        st.caption("Common causes: no internet access from the host, free-feed rate limit, symbol not available on that source, "
                   "or a missing API key. Press **Fetch fresh data** to retry.")
if not vol_ok:
    st.warning("Not enough history to estimate volatility; using 20% as a placeholder. Choose a longer History.")
if rf_live is None and source != providers.SRC_DEMO:
    st.caption(f"Risk-free rate: live feed unavailable ({rf_err or 'unknown'}) - using a 4.50% placeholder. Override it in the model tab.")

chg1 = float(df["Close"].pct_change().iloc[-1]) if len(df) > 1 else 0.0
chgP = float(df["Close"].iloc[-1] / df["Close"].iloc[0] - 1)
k = st.columns(5)
ui.kpi(k[0], "Last level", f"{spot:,.2f}", f"{res.ticker}" + (" · DEMO" if res.demo else ""))
ui.kpi(k[1], "1-day change", f"{chg1:+.2%}", f"{period}: {chgP:+.1%}")
ui.kpi(k[2], "30-day realised vol", f"{vol:.1%}", "annualised")
ui.kpi(k[3], "Risk-free rate", f"{rf:.2%}", rf_label or "placeholder")
ui.kpi(k[4], "Data points", f"{len(df)}", f"to {last_date:%d %b %Y}")
st.caption(f"Fetched {res.fetched_at} · source: {res.source} · symbol: {res.ticker}. Rates are USD-based; for non-USD markets set the rate yourself in the model tab.")

tab_data, tab_model, tab_chain, tab_plain = st.tabs(["📈 Market data", "🧮 Model simulation", "📋 Live option chain", "💬 In plain English"])

# ------------------------------------------------------------------------------------------- tab: data
with tab_data:
    d = df.copy()
    d["MA20"] = d["Close"].rolling(20).mean()
    d["rv30"] = np.log(d["Close"]).diff().rolling(30).std() * np.sqrt(252)
    f = go.Figure()
    f.add_scatter(x=d["Date"], y=d["Close"], name="Close", line=dict(color=ui.ACCENT, width=2))
    f.add_scatter(x=d["Date"], y=d["MA20"], name="20-day average", line=dict(color=ui.WARN, width=1.5, dash="dot"))
    f.update_layout(height=340, margin=dict(t=30, b=10), title=f"{res.ticker} - price history", legend=dict(orientation="h", y=1.12))
    st.plotly_chart(f, use_container_width=True)
    f2 = go.Figure(go.Scatter(x=d["Date"], y=d["rv30"] * 100, line=dict(color=ui.ACCENT2, width=2), fill="tozeroy"))
    f2.update_layout(height=250, margin=dict(t=30, b=10), title="Rolling 30-day realised volatility (%)", yaxis_title="% p.a.")
    st.plotly_chart(f2, use_container_width=True)
    with st.expander("Data table & download"):
        out = df[["Date", "Open", "High", "Low", "Close", "Volume"]]
        st.dataframe(out.tail(60), use_container_width=True)
        st.download_button("⬇️ Download data (CSV)", out.to_csv(index=False), f"{res.ticker}_{period}.csv", "text/csv")
    with st.expander("⚠️ Read before trusting the numbers"):
        st.markdown(
            "- **Proxy, not the firm's own feed.** Brokers do not publish free data, so the series is the main index of the firm's home market; "
            "commodity exchanges without a free feed use a global futures contract as a stand-in.\n"
            "- **Index levels are not tradable prices.** Options on an index are cash-settled; futures series are not spot prices.\n"
            "- **Free feeds are delayed and rate-limited.** Yahoo symbols were mapped from public knowledge and could not be test-fetched at build time; "
            "if one fails the app shows Demo mode and says why. Fix a mapping in `data/markets_registry.csv`.\n"
            "- **Currency.** Rates default to USD Treasury bills. Use a local rate for non-USD markets.")

# ------------------------------------------------------------------------------------------- tab: model
sig = f"{res.ticker}|{spot:.4f}|{vol:.4f}|{rf:.5f}"          # new data -> new default inputs
with tab_model:
    st.markdown("Inputs are **pre-filled from the data above** - change anything to explore. Strike is set as a % of the current level so it works for any market.")
    a = st.columns(3)
    kind = a[0].radio("Option type", ["call", "put"], horizontal=True, key="hub_sim_kind")
    style = a[1].radio("Exercise", ["European", "American"], horizontal=True, key="hub_sim_style")
    lattice = a[2].radio("Lattice", ["Binomial", "Trinomial"], horizontal=True, key="hub_sim_lat")
    am = style == "American"

    b = st.columns(4)
    S0 = b[0].number_input("Level S₀", min_value=1e-4, max_value=1e9, value=float(spot), step=float(max(spot / 1000, 1e-4)),
                           format="%.4f", key=f"hub_sim_S0|{sig}")
    mny = b[1].slider("Strike as % of S₀", 70, 130, 100, 1, key="hub_sim_m")
    T = b[2].slider("Maturity (years)", 0.05, 2.0, 0.25, 0.05, key="hub_sim_T")
    N = b[3].slider("Tree steps N", 10, 400, 100, 10, key="hub_sim_N")
    K = round(S0 * mny / 100, 4)

    v = st.columns(2)
    vmode = v[0].radio("Volatility source", ["Realised 30-day (data)", "Implied ATM (option chain)", "Manual"], key="hub_sim_vm")
    sigma, vnote = vol, f"realised {vol:.1%}"
    if vmode.startswith("Implied"):
        ch, ch_err = market.get_option_chain(ticker, nonce) if ticker else (None, "no ticker")
        iv = providers.atm_implied_vol(ch, S0) if ch else None
        if iv:
            sigma, vnote = iv, f"implied {iv:.1%} (expiry {ch['expiry']})"
        else:
            v[0].warning(f"Implied vol unavailable ({ch_err or 'quotes unusable'}); using realised vol.")
    elif vmode == "Manual":
        sigma = v[0].slider("Volatility σ (%)", 1.0, 150.0, float(min(max(round(vol * 100), 1), 150)), 1.0, key=f"hub_sim_sg|{sig}") / 100
        vnote = f"manual {sigma:.1%}"
    rmode = v[1].radio("Interest rate source", ["Live (T-bill / FRED)", "Manual"], key="hub_sim_rm")
    r, rnote = rf, f"{rf:.2%}" + ("" if rf_live is not None else " (placeholder)")
    if rmode == "Manual":
        r = v[1].slider("Risk-free rate r (%)", 0.0, 20.0, float(min(max(round(rf * 100, 2), 0.0), 20.0)), 0.05, key=f"hub_sim_r|{sig}") / 100
        rnote = f"manual {r:.2%}"
    sigma = float(min(max(sigma, 0.01), 3.0))
    st.caption(f"Using σ = {sigma:.1%} ({vnote}), r = {rnote}, K = {K:,.4f}.")

    engine = P.binomial if lattice == "Binomial" else P.trinomial
    try:
        price = engine(S0, K, r, sigma, T, N, kind, am)
        res_i = E.interpret(S0, K, r, sigma, T, N, kind, am)
    except Exception as ex:                                   # never show a stack trace to a user
        st.error(f"The model could not price this combination ({type(ex).__name__}). Try fewer steps or different inputs.")
        st.stop()
    g = res_i["greeks"]
    m = st.columns(4)
    ui.kpi(m[0], f"{style} {kind} price", f"{price:.4f}", lattice)
    ui.kpi(m[1], "Black–Scholes (Euro.)", f"{res_i['bs']:.4f}", "analytic benchmark")
    conf = res_i["confidence"]
    ui.kpi(m[2], "Numerical confidence", "n/a" if conf is None else f"{conf:.0%}", "closeness to BS")
    ui.kpi(m[3], "Time value", f"{res_i['time_value']:.4f}", f"intrinsic {res_i['intrinsic']:.4f}")
    gk = st.columns(3)
    ui.kpi(gk[0], "Delta", f"{g['delta']:+.4f}", "per 1 move in S₀")
    ui.kpi(gk[1], "Gamma", f"{g['gamma']:.4f}")
    ui.kpi(gk[2], "Vega (per 1 vol-pt)", f"{g['vega_1pct']:.4f}")
    if lattice == "Trinomial":
        st.caption("Greeks and the confidence score are computed on the binomial lattice (the project's reference engine).")

    st.markdown("#### What this means")
    for line in res_i["summary"]:
        st.markdown("- " + line)
    for line in res_i["recommendations"]:
        st.info(line)

    spots = np.linspace(0.5 * S0, 1.5 * S0, 50)
    nn = min(N, 100)
    vals = [P.binomial(s, K, r, sigma, T, nn, kind, am) for s in spots]
    pay = np.maximum(spots - K, 0) if kind == "call" else np.maximum(K - spots, 0)
    fg = go.Figure()
    fg.add_scatter(x=spots, y=vals, name="Option value today", line=dict(color=ui.ACCENT, width=3))
    fg.add_scatter(x=spots, y=pay, name="Payoff at expiry", line=dict(color=ui.WARN, dash="dash"))
    fg.add_vline(x=S0, line_dash="dot", annotation_text="now")
    fg.update_layout(title="Option value vs underlying level", xaxis_title="Level", yaxis_title="Value", height=360, margin=dict(t=50, b=10))
    st.plotly_chart(fg, use_container_width=True)

    ladder = []
    for pct in (90, 92.5, 95, 97.5, 100, 102.5, 105, 107.5, 110):
        kk = round(S0 * pct / 100, 4)
        ladder.append({"Strike": kk, "% of S₀": pct,
                       "Call (model)": P.binomial(S0, kk, r, sigma, T, min(N, 150), "call", am),
                       "Put (model)": P.binomial(S0, kk, r, sigma, T, min(N, 150), "put", am),
                       "Call (BS)": P.black_scholes(S0, kk, r, sigma, T, "call"),
                       "Put (BS)": P.black_scholes(S0, kk, r, sigma, T, "put")})
    ladder = pd.DataFrame(ladder)
    st.markdown("#### Model option ladder")
    st.dataframe(ladder.style.format(precision=4), use_container_width=True)
    st.download_button("⬇️ Download ladder (CSV)", ladder.to_csv(index=False), f"{res.ticker}_model_ladder.csv", "text/csv")
    st.caption("Want deeper analysis (hedging, Asian options, convergence, Shapley attribution)? Open **Advanced Analytics** or **Explainability** from the menu and enter these inputs.")

years_label = f"{round(T * 12)}-month" if T < 1 else f"{T:.2f}-year"
hub_ctx = dict(
    name=row["name"], country=row["country"], segment=row["segment"], proxy_type=row["proxy_type"],
    ticker=res.ticker, ticker_label=row["ticker_label"], source=res.source, demo=bool(res.demo),
    last=spot, vol=vol, rf=rf, as_of=f"{last_date:%Y-%m-%d}",
    model=dict(kind=kind, style=style, K=K, moneyness=mny / 100, years_label=years_label, price=price, bs=res_i["bs"],
               intrinsic=res_i["intrinsic"], time_value=res_i["time_value"], delta=g["delta"], gamma=g["gamma"],
               vega_1pct=g["vega_1pct"], sigma_used=sigma, r_used=r),
    model_args=dict(S0=S0, K=K, r=r, sigma=sigma, T=T, N=N, kind=kind, american=am),
)
assistant.set_context("hub", hub_ctx)

# ------------------------------------------------------------------------------------------- tab: chain
with tab_chain:
    st.markdown("Compare the model with **real traded option quotes** (Yahoo Finance; US-listed stocks/ETFs and major indices only). "
                "Calibration check: *model @ market IV* should land close to the market quote.")
    if st.toggle("Load live option chain", key="hub_chain_on", help="Off by default to avoid unnecessary network calls."):
        if not ticker:
            st.info("No ticker is mapped for this market.")
        else:
            with st.spinner("Loading option chain…"):
                chain, cerr = market.get_option_chain(ticker, nonce)
            if chain is None:
                st.warning(f"No option chain available for {ticker}: {cerr}. Try a plain US ticker such as SPY or AAPL in **Ticker override**.")
            else:
                try:
                    exp = pd.Timestamp(chain["expiry"])
                    Tc = max((exp.normalize() - pd.Timestamp.today().normalize()).days, 1) / 365.0
                    amc = not ticker.startswith("^")        # index options are European; single stocks/ETFs American
                    ui.banner("info", f"Expiry {chain['expiry']} ({Tc * 365:.0f} days).", f"Model exercise style: {'American' if amc else 'European'}.")
                    for side, kd in (("calls", "call"), ("puts", "put")):
                        dd = chain[side]
                        idx = np.argsort((dd["strike"] - spot).abs().to_numpy())[:6]
                        dd = dd.iloc[idx].sort_values("strike")
                        rows = []
                        for _, q in dd.iterrows():
                            bid, ask, lastp = float(q.get("bid", 0) or 0), float(q.get("ask", 0) or 0), float(q.get("lastPrice", 0) or 0)
                            iv = float(q.get("impliedVolatility", float("nan")))
                            rows.append({"Strike": q["strike"], "Bid": bid, "Ask": ask, "Last": lastp,
                                         "Mkt IV": iv if np.isfinite(iv) and iv > 0.02 else np.nan,
                                         "Model @ realised vol": P.binomial(spot, float(q["strike"]), r, sigma, Tc, 120, kd, amc),
                                         "Model @ market IV": P.binomial(spot, float(q["strike"]), r, iv, Tc, 120, kd, amc) if np.isfinite(iv) and iv > 0.02 else np.nan,
                                         "Volume": q.get("volume"), "Open interest": q.get("openInterest")})
                        st.markdown(f"**{side.capitalize()}**")
                        st.dataframe(pd.DataFrame(rows).style.format(precision=4, na_rep="–"), use_container_width=True)
                    st.caption("Quotes can be stale outside market hours and wide for illiquid strikes; Yahoo marks junk IVs very low - these are shown as –.")
                except Exception as ex:
                    st.warning(f"Could not process the chain ({type(ex).__name__}).")

# ------------------------------------------------------------------------------------------- tab: plain English
with tab_plain:
    st.markdown(assistant.plain_summary({"hub": hub_ctx}))
    st.markdown("##### Key words, in plain language")
    for term, q in [("Option", "what is an option"), ("Volatility", "what is volatility"), ("Risk-free rate", "what is the risk-free rate"),
                    ("Time value", "what is the option price premium"), ("Exchange vs broker", "difference between exchange and broker"),
                    ("Proxy / benchmark", "why is this a proxy"), ("Delta", "what is delta")]:
        with st.expander(term):
            st.markdown(assistant.answer_rules(q, {"hub": hub_ctx}))
    st.caption("Still puzzled? Open **🤖 AI Assistant** in the sidebar - it knows which market and numbers you are looking at.")
ui.disclaimer()
