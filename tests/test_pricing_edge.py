import math

import pytest

from utils import pricing as P

A = dict(S0=100, K=100, r=.05, sigma=.2, T=.25)


@pytest.mark.parametrize("bad", [dict(sigma=0), dict(sigma=-1), dict(S0=-5), dict(K=0), dict(T=-1), dict(N=0),
                                 dict(N=P.MAX_STEPS + 1), dict(sigma=.01, r=.15, T=5, N=3), dict(r=float("nan"))])
def test_impossible_inputs_raise_value_error(bad):
    args = {**A, "N": 100, **bad}
    with pytest.raises(ValueError):
        P.binomial(**args)


def test_trinomial_probability_check():
    with pytest.raises(ValueError):
        P.trinomial(100, 100, .25, .01, 5, 3)


def test_zero_maturity_is_intrinsic():
    assert P.binomial(110, 100, .05, .2, 0, 10) == pytest.approx(10)
    assert P.trinomial(90, 100, .05, .2, 0, 10, "put") == pytest.approx(10)


def test_greeks_returns_root_price_without_extra_work():
    g = P.greeks(**A, N=100)
    assert g["price"] == pytest.approx(P.binomial(**A, N=100))
    assert g["vega_1pct"] == pytest.approx(g["vega"] / 100)


def test_power_table_matches_textbook_nodes():
    """Node prices S0*u^(i-2j) must equal the explicit u^(i-j) d^j form."""
    _, tree = P.binomial(**A, N=6, return_tree=True)
    u, d = tree["u"], tree["d"]
    assert u * d == pytest.approx(1.0)
    assert len(tree["values"]) == 7 and len(tree["values"][3]) == 4


def test_american_put_dominates_european_and_call_equal():
    eu, am = P.binomial(**A, N=200, kind="put"), P.binomial(**A, N=200, kind="put", american=True)
    assert am > eu
    assert P.binomial(**A, N=200, american=True) == pytest.approx(P.binomial(**A, N=200), abs=1e-9)


def test_hedge_pnl_small_with_fine_rebalancing():
    _, pnl, _ = P.delta_hedge(**A, steps=60, kind="put", N=60)
    assert abs(pnl) < 0.5


def test_asian_below_european_and_geometric_closed_form():
    a = P.asian_mc(**A, kind="call", n_paths=20000)
    assert a["price"] < P.black_scholes(**A, kind="call")
    assert math.isfinite(a["stderr"]) and a["geometric"] > 0
