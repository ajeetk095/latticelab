"""One shared option scenario for the whole app (replaces the per-page sidebars with different key prefixes).

The scenario lives in ``st.session_state["scn"]`` (a plain dict that Streamlit never garbage-collects), and the
input widgets are rebuilt from it on every page.  Programmatic updates (e.g. "open this market in the Price
studio") bump a version number that is part of every widget key, so the widgets are recreated with the new values
- no fighting with Streamlit's widget-state cleanup and no out-of-range crashes (values are clamped first).
"""
from __future__ import annotations

import streamlit as st

DEFAULT = dict(S0=100.0, K=100.0, r=0.05, sigma=0.20, T=0.25, N=100,
               kind="call", style="European", lattice="Binomial")
LIMITS = dict(S0=(1e-4, 1e9), K=(1e-4, 1e9), r=(0.0, 0.25), sigma=(0.01, 1.5), T=(0.02, 10.0), N=(3, 1000))
KINDS, STYLES, LATTICES = ("call", "put"), ("European", "American"), ("Binomial", "Trinomial")


def clamp(values: dict) -> dict:
    out = dict(DEFAULT)
    out.update({k: v for k, v in values.items() if k in DEFAULT})
    for k, (lo, hi) in LIMITS.items():
        out[k] = min(max(float(out[k]), lo), hi)
    out["N"] = int(round(out["N"]))
    out["kind"] = out["kind"] if out["kind"] in KINDS else "call"
    out["style"] = out["style"] if out["style"] in STYLES else "European"
    out["lattice"] = out["lattice"] if out["lattice"] in LATTICES else "Binomial"
    return out


def get() -> dict:
    if "scn" not in st.session_state:
        st.session_state["scn"] = dict(DEFAULT)
    return st.session_state["scn"]


def update(**values) -> dict:
    """Programmatic change (safe to call before ``st.switch_page``). Values are clamped to the UI limits."""
    scn = clamp({**get(), **values})
    st.session_state["scn"] = scn
    st.session_state["scn_ver"] = st.session_state.get("scn_ver", 0) + 1
    return scn


def reset() -> dict:
    return update(**DEFAULT)


def args(scn: dict | None = None) -> tuple:
    """(S0, K, r, sigma, T, N) in the order the pricing engine expects."""
    s = scn or get()
    return s["S0"], s["K"], s["r"], s["sigma"], s["T"], int(s["N"])


def moneyness_text(scn: dict) -> str:
    from . import explain as E
    return f"K/S₀ = {scn['K'] / scn['S0']:.2f} · {E.moneyness_label(scn['S0'], scn['K'], scn['kind'])} {scn['kind']}"


def scenario_bar(show_N: bool = True, show_option: bool = True, show_lattice: bool = True) -> dict:
    """Render the inputs once (compact, in a bordered container) and return the current scenario dict."""
    scn = get()
    ver = st.session_state.get("scn_ver", 0)
    k = lambda name: f"scn_{name}_{ver}"            # noqa: E731
    with st.container(border=True):
        cols = st.columns(6 if show_N else 5)
        scn["S0"] = cols[0].number_input("Spot S₀", *LIMITS["S0"], value=scn["S0"], step=1.0, format="%.4f",
                                         key=k("S0"), help="Today's price of the underlying (stock, index or future).")
        scn["K"] = cols[1].number_input("Strike K", *LIMITS["K"], value=scn["K"], step=1.0, format="%.4f",
                                        key=k("K"), help="The fixed price in the option contract.")
        scn["r"] = cols[2].number_input("Rate r (%)", 0.0, 25.0, value=round(scn["r"] * 100, 4), step=0.25, format="%.2f",
                                        key=k("r"), help="Risk-free interest rate, annual.") / 100
        scn["sigma"] = cols[3].number_input("Volatility σ (%)", 1.0, 150.0, value=round(scn["sigma"] * 100, 4), step=1.0,
                                            format="%.1f", key=k("sg"), help="How much the price typically moves in a year.") / 100
        scn["T"] = cols[4].number_input("Maturity T (yrs)", *LIMITS["T"], value=scn["T"], step=0.05, format="%.2f",
                                        key=k("T"), help="Time to expiry in years (0.25 = 3 months).")
        if show_N:
            scn["N"] = int(cols[5].number_input("Tree steps N", *LIMITS["N"], value=int(scn["N"]), step=10,
                                                key=k("N"), help="More steps = more accurate, slightly slower."))
        if show_option:
            o = st.columns([1, 1, 1, 2.2], vertical_alignment="center")
            scn["kind"] = _choice(o[0], "Type", KINDS, scn["kind"], k("kind"), fmt=str.capitalize)
            scn["style"] = _choice(o[1], "Exercise", STYLES, scn["style"], k("style"))
            if show_lattice:
                scn["lattice"] = _choice(o[2], "Lattice", LATTICES, scn["lattice"], k("lat"))
            o[3].caption(moneyness_text(scn))
    st.session_state["scn"] = scn
    st.session_state["_last_inputs"] = dict(S0=scn["S0"], K=scn["K"], r=scn["r"], sigma=scn["sigma"], T=scn["T"], N=scn["N"])
    return scn


def _choice(col, label, options, current, key, fmt=None):
    """Compact single-choice control that can never be 'deselected'."""
    pick = col.selectbox(label, options, index=list(options).index(current), key=key,
                         format_func=fmt or (lambda x: x))
    return pick
