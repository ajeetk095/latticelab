"""Core pricing engine (CRR binomial, Boyle trinomial, American, Asian, Greeks, hedging, Shapley).

Preserves the research logic of the original GWP1 notebook (reference values are locked by the test-suite).
Vectorised with NumPy.  Changes vs v1.1 are additive/hardening only:

* inputs are validated, so impossible requests raise a clear ``ValueError`` instead of returning garbage
  (e.g. a risk-neutral probability outside [0, 1] when ``sigma`` is tiny and ``r`` large, ``N`` far too big);
* the lattice node prices come from one pre-computed power table instead of two ``pow`` calls per step;
* ``greeks`` also returns the lattice price so callers (delta hedging, UI) do not price the same node twice.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm

MAX_STEPS = 5000          # hard cap: a lattice is O(N^2); this keeps worst-case latency bounded


@dataclass(frozen=True)
class Params:
    S0: float = 100.0
    K: float = 100.0
    r: float = 0.05
    sigma: float = 0.20
    T: float = 0.25
    N: int = 100


# ----------------------------------------------------------------------------- validation
def _check(S0, K, r, sigma, T, N=None, kind="call"):
    if kind not in ("call", "put"):
        raise ValueError(f"kind must be 'call' or 'put', got {kind!r}")
    if not all(math.isfinite(float(x)) for x in (S0, K, r, sigma, T)):
        raise ValueError("inputs must be finite numbers")
    if S0 <= 0 or K <= 0:
        raise ValueError("spot and strike must be positive")
    if sigma <= 0:
        raise ValueError("volatility must be positive")
    if T < 0:
        raise ValueError("maturity must not be negative")
    if N is not None and (int(N) != N or not 1 <= int(N) <= MAX_STEPS):
        raise ValueError(f"tree steps N must be an integer between 1 and {MAX_STEPS}")


def _check_prob(*probs):
    if any(not (-1e-12 <= p <= 1 + 1e-12) for p in probs):
        raise ValueError("risk-neutral probability is outside [0, 1] (no-arbitrage condition violated): "
                         "increase the number of steps N or the volatility, or lower the rate")


def _payoff(S, K, kind):
    return np.maximum(S - K, 0.0) if kind == "call" else np.maximum(K - S, 0.0)


def black_scholes(S0, K, r, sigma, T, kind="call"):
    if T <= 0 or sigma <= 0:
        return max(S0 - K, 0.0) if kind == "call" else max(K - S0, 0.0)
    d1 = (math.log(S0 / K) + (r + 0.5 * sigma**2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    if kind == "call":
        return S0 * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
    return K * math.exp(-r * T) * norm.cdf(-d2) - S0 * norm.cdf(-d1)


# ----------------------------------------------------------------------------- lattices
def binomial(S0, K, r, sigma, T, N=100, kind="call", american=False, return_tree=False):
    """CRR binomial tree. Returns price (and tree dict if requested)."""
    _check(S0, K, r, sigma, T, N, kind)
    N = int(N)
    if T == 0:
        v = float(_payoff(np.asarray(S0, float), K, kind))
        return (v, {"u": 1.0, "d": 1.0, "p": 0.5, "values": [np.array([v])]}) if return_tree else v
    dt = T / N
    u = math.exp(sigma * math.sqrt(dt))
    d = 1.0 / u
    p = (math.exp(r * dt) - d) / (u - d)
    _check_prob(p)
    disc = math.exp(-r * dt)
    pw = u ** np.arange(-N, N + 1)                 # u^e for e = -N..N ; node (i, j) has S0 * u^(i-2j)
    V = _payoff(S0 * pw[::2][::-1], K, kind)       # terminal nodes: exponents N, N-2, ..., -N
    vals = [V.copy()] if return_tree else None
    for i in range(N - 1, -1, -1):
        V = disc * (p * V[:-1] + (1 - p) * V[1:])
        if american:
            V = np.maximum(V, _payoff(S0 * pw[N - i:N + i + 1:2][::-1], K, kind))
        if return_tree:
            vals.append(V.copy())
    if return_tree:
        return float(V[0]), {"u": u, "d": d, "p": p, "values": vals[::-1]}
    return float(V[0])


def trinomial(S0, K, r, sigma, T, N=100, kind="call", american=False):
    """Boyle trinomial tree, u = exp(sigma*sqrt(2dt)); probabilities from Boyle (1986)."""
    _check(S0, K, r, sigma, T, N, kind)
    N = int(N)
    if T == 0:
        return float(_payoff(np.asarray(S0, float), K, kind))
    dt = T / N
    u = math.exp(sigma * math.sqrt(2 * dt))
    a = math.exp(r * dt / 2)
    b = math.exp(sigma * math.sqrt(dt / 2))
    pu = ((a - 1 / b) / (b - 1 / b)) ** 2
    pd = ((b - a) / (b - 1 / b)) ** 2
    pm = 1 - pu - pd
    _check_prob(pu, pd, pm)
    disc = math.exp(-r * dt)
    pw = u ** np.arange(-N, N + 1)
    V = _payoff(S0 * pw, K, kind)
    for i in range(N - 1, -1, -1):
        V = disc * (pu * V[2:] + pm * V[1:-1] + pd * V[:-2])
        if american:
            V = np.maximum(V, _payoff(S0 * pw[N - i:N + i + 1], K, kind))
    return float(V[0])


# ----------------------------------------------------------------------------- risk measures
def greeks(S0, K, r, sigma, T, N=100, kind="call", american=False, vega_bump=0.05):
    """Finite-difference Delta, Gamma and Vega.

    Vega follows the original notebook convention: forward difference with a +5 vol-point bump, quoted per 1.00
    of volatility (``vega``) and per 1 vol-point (``vega_1pct``).  Pass ``vega_bump=0.01`` for a tighter bump.
    Also returns the lattice ``price`` so callers need not price the root node again.
    """
    h = 0.01 * S0
    up = binomial(S0 + h, K, r, sigma, T, N, kind, american)
    dn = binomial(S0 - h, K, r, sigma, T, N, kind, american)
    mid = binomial(S0, K, r, sigma, T, N, kind, american)
    delta = (up - dn) / (2 * h)
    gamma = (up - 2 * mid + dn) / h**2
    vega_per_unit = (binomial(S0, K, r, sigma + vega_bump, T, N, kind, american) - mid) / vega_bump
    return {"delta": delta, "gamma": gamma, "vega": vega_per_unit, "vega_1pct": vega_per_unit / 100, "price": mid}


def parity_check(S0, K, r, sigma, T, N=100, american=False):
    c = binomial(S0, K, r, sigma, T, N, "call", american)
    p = binomial(S0, K, r, sigma, T, N, "put", american)
    lhs = c - p
    if not american:
        rhs = S0 - K * math.exp(-r * T)
        return {"call": c, "put": p, "lhs": lhs, "rhs": rhs, "residual": lhs - rhs, "holds": abs(lhs - rhs) < 1e-6 * max(1, S0)}
    lo, hi = S0 - K, S0 - K * math.exp(-r * T)
    return {"call": c, "put": p, "lhs": lhs, "lower": lo, "upper": hi, "holds": lo - 1e-9 <= lhs <= hi + 1e-9}


def convergence(S0, K, r, sigma, T, kind="call", steps=(5, 10, 25, 50, 100, 200, 400)):
    bs = black_scholes(S0, K, r, sigma, T, kind)
    rows = []
    for n in steps:
        b, t = binomial(S0, K, r, sigma, T, n, kind), trinomial(S0, K, r, sigma, T, n, kind)
        rows.append({"N": n, "Binomial": b, "Trinomial": t, "BlackScholes": bs,
                     "Binomial error": b - bs, "Trinomial error": t - bs})
    return rows


# ----------------------------------------------------------------------------- Asian options
def asian_mc(S0, K, r, sigma, T, steps=50, n_paths=20000, kind="put", seed=42):
    """Arithmetic-average Asian option by seeded Monte Carlo with geometric-Asian control variate."""
    _check(S0, K, r, sigma, T, None, kind)
    if T <= 0 or steps < 1 or n_paths < 2:
        raise ValueError("Asian pricing needs T > 0, steps >= 1 and at least 2 paths")
    rng = np.random.default_rng(seed)
    dt = T / steps
    z = rng.standard_normal((n_paths, steps))
    logp = math.log(S0) + np.cumsum((r - 0.5 * sigma**2) * dt + sigma * math.sqrt(dt) * z, axis=1)
    paths = np.exp(logp)
    arith = paths.mean(axis=1)
    geo = np.exp(logp.mean(axis=1))                 # geometric mean straight from the log-paths (no extra log())
    disc = math.exp(-r * T)
    pa, pg = disc * _payoff(arith, K, kind), disc * _payoff(geo, K, kind)
    gp = asian_geometric(S0, K, r, sigma, T, steps, kind)
    c = np.cov(pa, pg)
    beta = c[0, 1] / c[1, 1] if c[1, 1] > 0 else 0
    adj = pa - beta * (pg - gp)
    return {"price": float(adj.mean()), "stderr": float(adj.std(ddof=1) / math.sqrt(n_paths)),
            "naive": float(pa.mean()), "geometric": gp}


def asian_geometric(S0, K, r, sigma, T, n=50, kind="put"):
    """Closed-form discrete geometric Asian (Kemna-Vorst)."""
    dt = T / n
    t = dt * np.arange(1, n + 1)
    mu = math.log(S0) + (r - 0.5 * sigma**2) * t.mean()
    idx = np.arange(1, n + 1)
    var = sigma**2 * dt * np.sum(((n - idx + 1) / n) ** 2)     # variance of the mean of the log prices
    sd = math.sqrt(var)
    F = math.exp(mu + 0.5 * var)
    d1 = (mu - math.log(K) + var) / sd
    d2 = d1 - sd
    disc = math.exp(-r * T)
    if kind == "call":
        return disc * (F * norm.cdf(d1) - K * norm.cdf(d2))
    return disc * (K * norm.cdf(-d2) - F * norm.cdf(-d1))


# ----------------------------------------------------------------------------- simulation & hedging
def simulate_paths(S0, r, sigma, T, steps, n_paths=1, seed=7):
    rng = np.random.default_rng(seed)
    dt = T / steps
    z = rng.standard_normal((n_paths, steps))
    inc = (r - 0.5 * sigma**2) * dt + sigma * math.sqrt(dt) * z
    return S0 * np.exp(np.concatenate([np.zeros((n_paths, 1)), np.cumsum(inc, axis=1)], axis=1))


def delta_hedge(S0, K, r, sigma, T, steps=3, kind="put", path=None, seed=7, N=100, american=False):
    """Dynamic delta-hedging of a short option; returns table and final P&L.

    The writer sells the option, holds delta shares, cash earns e^{r dt}.
    Path may be supplied (list of steps+1 prices) else simulated under risk-neutral GBM.
    """
    if path is None:
        path = simulate_paths(S0, r, sigma, T, steps, 1, seed)[0]
    path = np.asarray(path, float)
    dt = T / steps
    g0 = greeks(path[0], K, r, sigma, T, N, kind, american)
    price0, delta0 = g0["price"], g0["delta"]
    cash = price0 - delta0 * path[0]
    rows = [{"t": 0.0, "S": path[0], "delta": delta0, "shares": delta0, "cash": cash,
             "option": price0, "portfolio": delta0 * path[0] + cash - price0}]
    shares = delta0
    for i in range(1, steps + 1):
        cash *= math.exp(r * dt)
        tau = T - i * dt
        S = path[i]
        if i < steps:
            g = greeks(S, K, r, sigma, tau, N, kind, american)
            opt, d = g["price"], g["delta"]
            cash -= (d - shares) * S
            shares = d
        else:
            opt = float(_payoff(np.array(S), K, kind))
            d = shares
        rows.append({"t": i * dt, "S": S, "delta": d, "shares": shares, "cash": cash,
                     "option": opt, "portfolio": shares * S + cash - opt})
    return rows, rows[-1]["portfolio"], path


# ----------------------------------------------------------------------------- explainability
def shapley_attribution(fn, base: dict, ref: dict):
    """Exact Shapley values of fn(**inputs) moving from ref -> base across all inputs."""
    from itertools import combinations
    from math import factorial
    keys = list(base)
    n = len(keys)
    cache = {}

    def v(S):
        key = frozenset(S)
        if key not in cache:
            cache[key] = fn(**{k: (base[k] if k in key else ref[k]) for k in keys})
        return cache[key]

    phi = {}
    for k in keys:
        others = [x for x in keys if x != k]
        tot = 0.0
        for s in range(n):
            w = factorial(s) * factorial(n - s - 1) / factorial(n)
            for sub in combinations(others, s):
                tot += w * (v(set(sub) | {k}) - v(set(sub)))
        phi[k] = tot
    return phi, v(set()), v(set(keys))
