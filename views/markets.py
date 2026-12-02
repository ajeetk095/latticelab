"""Markets - pick an exchange / broker (or type any ticker), pull live or demo data, price options on it.

Flow:  Segment -> Country -> Market/Firm  |  data settings  |  data -> volatility + rate -> pricing model -> explanation.
All widget keys start with ``hub_`` so a single callback resets the page.  The data + model block runs as a
*fragment*: changing a model input re-runs only that block (not the selectors), and auto-refresh (60 s) is optional.
"""
import re
import time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from api import market, providers
from utils import assistant, charts, compute, config, state, ui
from utils import registry as R

CUSTOM = "Custom ticker"
SEGMENTS = list(R.SEGMENTS) + [CUSTOM]
TERMS = [("Option", "what is an option"), ("Volatility", "what is volatility"), ("Risk-free rate", "what is the risk-free rate"),
         ("Time value", "what is the option price premium"), ("Exchange vs broker", "difference between exchange and broker"),
         ("Proxy / benchmark", "why is this a proxy"), ("Delta", "what is delta")]

ui.page_header("Markets", "Choose an exchange or brokerage (or any ticker), pull market data, and run it through the pricing model.")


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
top = st.columns([1.1, 1.1, 2.3])
segment = top[0].selectbox("Segment", SEGMENTS, key="hub_segment", on_change=_on_segment,
                           help="Exchanges are the marketplaces; brokerage firms give you access to them; "
                                "'Custom ticker' lets you type any Yahoo-style symbol.")
if segment == CUSTOM:
    typed = top[1].text_input("Ticker", "AAPL", key="hub_custom", max_chars=20, help="e.g. AAPL, SPY, ^GSPC, GC=F").strip().upper()
    top[2].caption("Any Yahoo Finance-style symbol: stocks (AAPL), ETFs (SPY), indices (^GSPC), futures (GC=F).")
    row = dict(id=0, name=typed or "—", short=typed, country="—", segment="Custom", group="", products="", ticker=typed,
               ticker_label=typed, alt_ticker="", proxy_type="", connector="yahoo", broker_api="", notes="")
else:
    country_opts = ["All countries"] + R.countries(reg, segment)
    if st.session_state.get("hub_country") not in country_opts:
        _pop("hub_country")
    country = top[1].selectbox("Country", country_opts, key="hub_country", on_change=_on_country)
    sub = R.filter_entities(reg, segment, country)
    if sub.empty:
        st.warning("No entries match this filter. Press **Reset**.")
        st.button("Reset", on_click=_reset_all, icon=":material/restart_alt:")
        st.stop()
    records = sub.to_dict("records")
    labels = {int(rec["id"]): R.label(rec) for rec in records}
    ids = list(labels)
    if st.session_state.get("hub_entity") not in ids:
        _pop("hub_entity")
    eid = top[2].selectbox("Market / firm (type to search)", ids, key="hub_entity", format_func=labels.get,
                           on_change=_on_entity, help=f"{len(ids)} match(es) out of {len(reg)} registry entries.")
    row = R.get(reg, eid)

bar = st.columns([4, 1.2, 1])
with bar[0].popover("Data settings", icon=":material/tune:"):
    source = st.selectbox("Data source", providers.SOURCES, key="hub_source",
                          help="Auto tries your keyed providers first (if configured), then free Yahoo Finance, then Demo.")
    period = st.selectbox("History", ["1mo", "3mo", "6mo", "1y", "2y"], index=2, key="hub_period")
    override = st.text_input("Ticker override (optional)", key="hub_ticker", max_chars=20,
                             placeholder=row["ticker"] or "e.g. AAPL, ^GSPC, GC=F",
                             help="Yahoo-style symbol. Leave empty to use the market's mapped benchmark.")
    auto = st.toggle("Auto-refresh every 60 s", False, key="hub_auto")
    stat = config.status(config.DATA_PROVIDERS)
    st.markdown("**Connectors** (status only – keys are never shown)")
    st.markdown(" ".join(ui.badge(("✓ " if stat[p] else "✗ ") + config.LABELS[p], "ok" if stat[p] else "off") for p in stat),
                unsafe_allow_html=True)
    st.caption("Add keys to `.streamlit/secrets.toml` (template: `.streamlit/secrets.toml.example`) or your host's environment "
               "variables, then restart. Yahoo Finance needs no key.")
bar[1].button("Fetch fresh data", on_click=_fresh, type="primary", width="stretch", icon=":material/sync:",
              help="Bypass the 5-minute cache and pull new prices.")
bar[2].button("Reset", on_click=_reset_all, width="stretch", icon=":material/restart_alt:", help="Clear every selection on this page.")

override = (override or "").strip().upper()
if override and not re.fullmatch(r"[A-Z0-9^.\-=]{1,20}", override):
    st.error("Ticker may contain only letters, digits and ^ . - = (max 20 characters).")
    st.stop()
default_ticker = row["ticker"]
ticker = override or default_ticker
alt = row["alt_ticker"] if ticker == default_ticker else ""
if st.session_state.pop("hub_throttled", False):
    st.info("Data was refreshed a moment ago – please wait a few seconds before fetching again (protects free API rate limits).")


# ------------------------------------------------------------------------------------------- 2) data + model (fragment)
def body(row: dict, ticker: str, alt: str, source: str, period: str):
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
        vol = config.DEFAULT_VOL
    rf = rf_live if rf_live is not None else config.DEFAULT_RF
    last_date = pd.Timestamp(df["Date"].iloc[-1])
    age_days = (pd.Timestamp.today().normalize() - last_date.normalize()).days

    if row["segment"] != "Custom":
        ui.entity_card(row, [ui.badge("DEMO DATA" if res.demo else f"LIVE · {res.source}", "demo" if res.demo else "live")])
    else:
        st.markdown(ui.badge("DEMO DATA" if res.demo else f"LIVE · {res.source}", "demo" if res.demo else "live")
                    + ui.badge(f"as of {last_date:%d %b %Y}"), unsafe_allow_html=True)
    if res.demo:
        ui.banner("demo", "Demo mode.", "These prices are synthetic (deterministic, seeded by the ticker) and are NOT real market data.")
    elif age_days > 5:
        ui.banner("warn", f"Latest data point is {age_days} days old.", "The market may be closed, on holiday, or the feed is delayed.")
    if res.demo or res.errors:
        with st.expander("Why am I seeing this? (connection details)", expanded=False):
            if not (ticker or alt):
                st.write("No ticker is mapped for this market. Use **Data settings → Ticker override**, or choose *Custom ticker*.")
            for e in res.errors:
                st.markdown(f"- {e}")
            if res.demo and not res.errors and source == providers.SRC_DEMO:
                st.write("You selected Demo (offline).")
            st.caption("Common causes: no internet access from the host, free-feed rate limit, symbol not available on that source, "
                       "or a missing API key. Press **Fetch fresh data** to retry.")
    if not vol_ok:
        st.warning("Not enough history to estimate volatility; using 20% as a placeholder. Choose a longer History.")

    chg1 = float(df["Close"].pct_change().iloc[-1]) if len(df) > 1 else 0.0
    chgP = float(df["Close"].iloc[-1] / df["Close"].iloc[0] - 1)
    ui.kpis([("Last level", f"{spot:,.2f}", f"{res.ticker}" + (" · DEMO" if res.demo else "")),
             ("1-day change", f"{chg1:+.2%}", f"{period}: {chgP:+.1%}"),
             ("30-day realised vol", f"{vol:.1%}", "annualised"),
             ("Risk-free rate", f"{rf:.2%}", rf_label or "placeholder")])
    st.caption(f"{len(df)} data points to {last_date:%d %b %Y} · fetched {res.fetched_at} · source {res.source} · symbol {res.ticker}. "
               "Rates are USD-based; for non-USD markets set the rate yourself in the model settings."
               + (" Auto-refresh re-runs every 60 s; new prices appear when the 5-minute cache expires." if auto else "")
               + (f" Risk-free feed unavailable ({rf_err})." if rf_live is None and source != providers.SRC_DEMO and rf_err else ""))

    # ---- model settings (always visible, so every section below sees the same inputs)
    sig = f"{res.ticker}|{spot:.4f}|{vol:.4f}|{rf:.5f}"                   # new data -> new default inputs
    with st.container(border=True):
        a = st.columns(6)
        kind = a[0].selectbox("Option type", state.KINDS, key="hub_sim_kind", format_func=str.capitalize)
        style = a[1].selectbox("Exercise", state.STYLES, key="hub_sim_style")
        lattice = a[2].selectbox("Lattice", state.LATTICES, key="hub_sim_lat")
        mny = a[3].number_input("Strike (% of level)", 70, 130, 100, 1, key="hub_sim_m")
        T = a[4].number_input("Maturity (yrs)", 0.05, 2.0, 0.25, 0.05, key="hub_sim_T")
        N = int(a[5].number_input("Tree steps N", 10, 400, 100, 10, key="hub_sim_N"))
        v = st.columns([1.3, 1, 1.3, 1], vertical_alignment="bottom")
        S0 = v[0].number_input("Level S₀", min_value=1e-4, max_value=1e9, value=float(spot), step=1.0,
                               format="%.4f", key=f"hub_sim_S0|{sig}")
        vmode = v[1].selectbox("Volatility", ["Realised 30-day", "Implied ATM (chain)", "Manual"], key="hub_sim_vm")
        sigma, vnote = vol, f"realised {vol:.1%}"
        if vmode.startswith("Implied"):
            ch, ch_err = market.get_option_chain(ticker, nonce) if ticker else (None, "no ticker")
            iv = providers.atm_implied_vol(ch, S0) if ch else None
            if iv:
                sigma, vnote = iv, f"implied {iv:.1%} (expiry {ch['expiry']})"
            else:
                v[1].warning(f"Implied vol unavailable ({ch_err or 'quotes unusable'}); using realised vol.")
        elif vmode == "Manual":
            sigma = v[1].number_input("σ (%)", 1.0, 150.0, float(min(max(round(vol * 100), 1), 150)), 1.0,
                                      key=f"hub_sim_sg|{sig}") / 100
            vnote = f"manual {sigma:.1%}"
        rmode = v[2].selectbox("Interest rate", ["Live (T-bill / FRED)", "Manual"], key="hub_sim_rm")
        r, rnote = rf, f"{rf:.2%}" + ("" if rf_live is not None else " (placeholder)")
        if rmode == "Manual":
            r = v[3].number_input("r (%)", 0.0, 25.0, float(min(max(round(rf * 100, 2), 0.0), 25.0)), 0.05,
                                  key=f"hub_sim_r|{sig}") / 100
            rnote = f"manual {r:.2%}"
        sigma = float(min(max(sigma, 0.01), 3.0))
        K = round(S0 * mny / 100, 4)
        st.caption(f"Using σ = {sigma:.1%} ({vnote}) · r = {rnote} · K = {K:,.4f}")

    am = style == "American"
    try:
        res_i = compute.analyse(S0, K, r, sigma, T, N, kind, am, lattice)
    except ValueError as ex:                                          # never show a stack trace to a user
        st.error(f"The model could not price this combination: {ex}")
        return
    price, g = res_i["lattice_price"], res_i["greeks"]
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

    view = ui.sections(["Model", "Market data", "Option chain", "In plain English"], "hub_view")

    if view == "Model":
        rel = res_i["rel_error"]
        ui.kpis([(f"{style} {kind} price", f"{price:.4f}", f"{lattice} lattice"),
                 ("Black–Scholes (European)", f"{res_i['bs']:.4f}", "analytic benchmark"),
                 ("Accuracy vs Black–Scholes", "n/a" if rel is None else f"{rel:.2%}", "American: no closed form" if rel is None else "relative error"),
                 ("Time value", f"{res_i['time_value']:.4f}", f"intrinsic {res_i['intrinsic']:.4f}")])
        st.caption(f"Delta {g['delta']:+.4f} · Gamma {g['gamma']:.4f} · Vega {g['vega_1pct']:.4f} per vol-point"
                   + (" · Greeks and accuracy use the binomial lattice." if lattice == "Trinomial" else ""))
        left, right = st.columns([1, 1.5])
        with left:
            with st.container(border=True):
                st.markdown("**What this means**")
                for line in res_i["summary"]:
                    st.markdown("- " + line)
                for line in res_i["recommendations"]:
                    st.markdown("- 💡 " + line)
            if st.button("Open in Price studio", key="hub_open_price", width="stretch", icon=":material/arrow_forward:"):
                state.update(S0=S0, K=K, r=r, sigma=sigma, T=T, N=N, kind=kind, style=style, lattice=lattice)
                st.switch_page("views/price.py")
        with right:
            spots, vals, pay = compute.value_curve(S0, K, r, sigma, T, N, kind, am)
            fg = go.Figure()
            fg.add_trace(charts.line(spots, vals, "Option value today"))
            fg.add_trace(charts.line(spots, pay, "Payoff at expiry", color=charts.WARN, width=2, dash="dash"))
            fg.add_vline(x=S0, line_dash="dot", line_color="rgba(128,128,160,.7)", annotation_text="now")
            charts.style(fg, height=330, legend=True, x="Level", y="Value")
            charts.show(fg, alt="Option value versus underlying level")
        with st.expander("Model option ladder (strikes 90–110 % of level)"):
            lad = compute.ladder(S0, r, sigma, T, N, am)
            st.dataframe(lad.style.format(precision=4), width="stretch")
            st.download_button("Download ladder (CSV)", lad.to_csv(index=False), f"{res.ticker}_model_ladder.csv", "text/csv",
                               icon=":material/download:")
        st.caption("Want deeper analysis (hedging, Asian options, convergence, Shapley attribution)? Open **Analyze** and enter these inputs.")

    elif view == "Market data":
        d = df.copy()
        d["MA20"] = d["Close"].rolling(20).mean()
        d["rv30"] = np.log(d["Close"]).diff().rolling(30).std() * np.sqrt(252)
        st.markdown("**Price history**")
        f = go.Figure()
        f.add_trace(charts.line(d["Date"], d["Close"], "Close"))
        f.add_trace(charts.line(d["Date"], d["MA20"], "20-day average", color=charts.WARN, width=1.5, dash="dot"))
        charts.show(charts.style(f, height=320, legend=True), alt=f"{res.ticker} price history with 20-day average")
        st.markdown("**Rolling 30-day realised volatility (%)**")
        f2 = go.Figure(charts.line(d["Date"], d["rv30"] * 100, "30-day vol", color=charts.ACCENT2, fill="tozeroy"))
        charts.show(charts.style(f2, height=230, y="% p.a."), alt="Rolling 30-day realised volatility")
        with st.expander("Data table & download"):
            out = df[["Date", "Open", "High", "Low", "Close", "Volume"]]
            st.dataframe(out.tail(60), width="stretch")
            st.download_button("Download data (CSV)", out.to_csv(index=False), f"{res.ticker}_{period}.csv", "text/csv",
                               icon=":material/download:")
        with st.expander("⚠️ Read before trusting the numbers"):
            st.markdown(
                "- **Proxy, not the firm's own feed.** Brokers do not publish free data, so the series is the main index of the firm's home market; "
                "commodity exchanges without a free feed use a global futures contract as a stand-in.\n"
                "- **Index levels are not tradable prices.** Options on an index are cash-settled; futures series are not spot prices.\n"
                "- **Free feeds are delayed and rate-limited.** Yahoo symbols were mapped from public knowledge; "
                "if one fails the app shows Demo mode and says why. Fix a mapping in `data/markets_registry.csv`.\n"
                "- **Currency.** Rates default to USD Treasury bills. Use a local rate for non-USD markets.\n"
                "- **Real-time means latest available.** Free endpoints can be delayed or rate-limited and prices are cached for five minutes; "
                "this is not tick-level data - the latest underlying data are passed to a deterministic pricing model.")

    elif view == "Option chain":
        st.markdown("Compare the model with **real traded option quotes** (Yahoo Finance; US-listed stocks/ETFs and major indices only). "
                    "Calibration check: *model @ market IV* should land close to the market quote.")
        if st.toggle("Load live option chain", key="hub_chain_on", help="Off by default to avoid unnecessary network calls."):
            if not ticker:
                st.info("No ticker is mapped for this market.")
            else:
                with st.spinner("Loading option chain…"):
                    chain, cerr = market.get_option_chain(ticker, nonce)
                if chain is None:
                    st.warning(f"No option chain available for {ticker}: {cerr}. Try a plain US ticker such as SPY or AAPL.")
                else:
                    _render_chain(chain, ticker, spot, r, sigma)

    else:
        st.markdown(assistant.plain_summary({"hub": hub_ctx}))
        pick = st.selectbox("Look up a term", [t for t, _ in TERMS], key="hub_term")
        st.markdown(assistant.answer_rules(dict(TERMS)[pick], {"hub": hub_ctx}))
        st.caption("Still puzzled? Open **AI assistant** in the sidebar – it knows which market and numbers you are looking at.")


def _render_chain(chain, ticker, spot, r, sigma):
    from utils import pricing as P
    try:
        exp = pd.Timestamp(chain["expiry"])
        Tc = max((exp.normalize() - pd.Timestamp.today().normalize()).days, 1) / 365.0
        amc = not ticker.startswith("^")                       # index options are European; single stocks/ETFs American
        ui.banner("info", f"Expiry {chain['expiry']} ({Tc * 365:.0f} days).", f"Model exercise style: {'American' if amc else 'European'}.")
        for side, kd in (("calls", "call"), ("puts", "put")):
            dd = chain[side]
            idx = np.argsort((dd["strike"] - spot).abs().to_numpy())[:6]
            dd = dd.iloc[idx].sort_values("strike")
            rows = []
            for _, q in dd.iterrows():
                bid, ask, lastp = float(q.get("bid", 0) or 0), float(q.get("ask", 0) or 0), float(q.get("lastPrice", 0) or 0)
                iv = float(q.get("impliedVolatility", float("nan")))
                good_iv = np.isfinite(iv) and iv > 0.02
                rows.append({"Strike": q["strike"], "Bid": bid, "Ask": ask, "Last": lastp,
                             "Mkt IV": iv if good_iv else np.nan,
                             "Model @ realised vol": P.binomial(spot, float(q["strike"]), r, sigma, Tc, 120, kd, amc),
                             "Model @ market IV": P.binomial(spot, float(q["strike"]), r, iv, Tc, 120, kd, amc) if good_iv else np.nan,
                             "Volume": q.get("volume"), "Open interest": q.get("openInterest")})
            st.markdown(f"**{side.capitalize()}**")
            st.dataframe(pd.DataFrame(rows).style.format(precision=4, na_rep="–"), width="stretch")
        st.caption("Quotes can be stale outside market hours and wide for illiquid strikes; Yahoo marks junk IVs very low – shown as –.")
    except Exception as ex:
        st.warning(f"Could not process the chain ({type(ex).__name__}).")


frag = st.fragment(run_every=60 if auto else None)(body)
frag(row, ticker, alt, source, period)
