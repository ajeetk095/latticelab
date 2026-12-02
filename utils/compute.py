"""Cached analytics used by the views.

Every function is pure and takes only hashable arguments, so ``st.cache_data`` can memoise it: moving one slider
re-prices only what actually changed and everything else is served from memory.  The engine itself lives in
``utils.pricing`` (no Streamlit) - this module only adds memoisation and tidy return types.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from . import explain as E
from . import pricing as P

cached = st.cache_data(show_spinner=False, max_entries=256)

REF = dict(S0=100.0, K=100.0, r=0.05, sigma=0.20, T=0.25)          # reference scenario used by several studies


def engine(lattice: str):
    return P.binomial if lattice == "Binomial" else P.trinomial


@cached
def analyse(S0, K, r, sigma, T, N, kind, american, lattice="Binomial"):
    """Headline price (selected lattice) + Greeks + plain-language reading. One cached call per scenario."""
    price = engine(lattice)(S0, K, r, sigma, T, N, kind, american)
    g = P.greeks(S0, K, r, sigma, T, N, kind, american)
    res = E.interpret(S0, K, r, sigma, T, N, kind, american, price=price, g=g)
    res["lattice_price"] = price
    return res


@cached
def value_curve(S0, K, r, sigma, T, N, kind, american, n=50):
    """Option value today vs spot, plus the payoff at expiry."""
    spots = np.linspace(0.5 * S0, 1.5 * S0, n)
    vals = np.array([P.binomial(s, K, r, sigma, T, min(N, 100), kind, american) for s in spots])
    pay = np.maximum(spots - K, 0) if kind == "call" else np.maximum(K - spots, 0)
    return spots, vals, pay


@cached
def convergence_table(S0, K, r, sigma, T, kind):
    return pd.DataFrame(P.convergence(S0, K, r, sigma, T, kind))


@cached
def strike_study(S0, r, sigma, T, N=100):
    ks = np.linspace(0.8 * S0, 1.2 * S0, 9)
    rows = [{"K": k,
             "Euro call": P.binomial(S0, k, r, sigma, T, N, "call"), "Amer call": P.binomial(S0, k, r, sigma, T, N, "call", True),
             "Euro put": P.binomial(S0, k, r, sigma, T, N, "put"), "Amer put": P.binomial(S0, k, r, sigma, T, N, "put", True)}
            for k in ks]
    d = pd.DataFrame(rows)
    d["Early-exercise premium (put)"] = d["Amer put"] - d["Euro put"]
    return d


@cached
def parity(S0, K, r, sigma, T, N=100):
    return P.parity_check(S0, K, r, sigma, T, N), P.parity_check(S0, K, r, sigma, T, N, american=True)


@cached
def hedge(S0, K, r, sigma, T, steps, kind, seed, N):
    rows, pnl, path = P.delta_hedge(S0, K, r, sigma, T, int(steps), kind, seed=int(seed), N=int(N))
    return pd.DataFrame(rows), float(pnl), np.asarray(path)


@cached
def asian(S0, K, r, sigma, T, kind, n_paths):
    return P.asian_mc(S0, K, r, sigma, T, 50, int(n_paths), kind), P.black_scholes(S0, K, r, sigma, T, kind)


@cached
def attribution(S0, K, r, sigma, T, ref_S0, ref_K, ref_r, ref_sigma, ref_T, kind, american, N):
    base = dict(S0=S0, K=K, r=r, sigma=sigma, T=T)
    ref = dict(S0=ref_S0, K=ref_K, r=ref_r, sigma=ref_sigma, T=ref_T)
    return E.attribution(base, ref, kind, american, N)


@cached
def global_importance(kind, american):
    """Mean |Shapley| over 25 random scenarios around the reference (strike held fixed)."""
    rng = np.random.default_rng(0)
    rows = []
    for _ in range(25):
        b = dict(S0=rng.uniform(80, 120), K=100, r=rng.uniform(0.0, .08), sigma=rng.uniform(.1, .5), T=rng.uniform(.1, 1.0))
        ph, _, _ = E.attribution(b, REF, kind, american, 30)
        rows.append({k: abs(v) for k, v in ph.items()})
    return pd.DataFrame(rows).mean().rename(index=E.LABELS).sort_values()


@cached
def sensitivity_curve(S0, K, r, sigma, T, name, kind, american, N):
    base = dict(S0=S0, K=K, r=r, sigma=sigma, T=T)
    lo, hi = {"S0": (.6 * S0, 1.4 * S0), "K": (.6 * K, 1.4 * K), "r": (0, .15), "sigma": (.05, 1.0), "T": (.05, 2.0)}[name]
    grid = np.linspace(lo, hi, 40)
    return grid, E.sensitivity(base, name, grid, kind, american, N)


@cached
def price_surface(S0, K, r, T, kind, american):
    xs, ys = np.linspace(.6 * S0, 1.4 * S0, 15), np.linspace(.1, .8, 15)
    return xs, ys, np.array([[P.binomial(x, K, r, s, T, 40, kind, american) for x in xs] for s in ys])


@cached
def input_correlation(kind, american):
    rng = np.random.default_rng(1)
    samp = pd.DataFrame({"S0": rng.uniform(70, 130, 300), "r": rng.uniform(0, .08, 300),
                         "sigma": rng.uniform(.1, .6, 300), "T": rng.uniform(.1, 1.5, 300)})
    samp["price"] = [P.binomial(a.S0, 100, a.r, a.sigma, a.T, 30, kind, american) for a in samp.itertuples()]
    return samp.corr()


@cached
def feature_ranking(S0, K, r, sigma, T):
    base = dict(S0=S0, K=K, r=r, sigma=sigma, T=T)
    rows = []
    for kd in ("call", "put"):
        ph, _, _ = E.attribution(base, REF, kd, False, 40)
        rows += [{"Option": kd, "Feature": E.LABELS[k], "|impact|": abs(v)} for k, v in ph.items()]
    return pd.DataFrame(rows)


@cached
def error_study(r):
    rng = np.random.default_rng(3)
    errs = []
    for _ in range(150):
        s, k_, v, t_ = rng.uniform(80, 120), rng.uniform(80, 120), rng.uniform(.1, .6), rng.uniform(.1, 1.5)
        errs.append(P.binomial(s, k_, r, v, t_, 100, "call") - P.black_scholes(s, k_, r, v, t_, "call"))
    return np.array(errs)


@cached
def ladder(S0, r, sigma, T, N, american):
    rows = []
    for pct in (90, 92.5, 95, 97.5, 100, 102.5, 105, 107.5, 110):
        kk = round(S0 * pct / 100, 4)
        n = min(N, 150)
        rows.append({"Strike": kk, "% of S₀": pct,
                     "Call (model)": P.binomial(S0, kk, r, sigma, T, n, "call", american),
                     "Put (model)": P.binomial(S0, kk, r, sigma, T, n, "put", american),
                     "Call (BS)": P.black_scholes(S0, kk, r, sigma, T, "call"),
                     "Put (BS)": P.black_scholes(S0, kk, r, sigma, T, "put")})
    return pd.DataFrame(rows)


@cached
def compare_scenarios(K, r, T, N, rows: tuple):
    """rows = ((name, spot, sigma), ...) -> long DataFrame of call/put prices."""
    return pd.DataFrame([{"Scenario": n, "Type": kd, "Price": P.binomial(s, K, r, v, T, N, kd, False)}
                         for n, s, v in rows for kd in ("call", "put")])
