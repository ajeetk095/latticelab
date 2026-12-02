"""Batch pricing of a scenarios table (CSV upload).  Pure pandas - no Streamlit - so it is unit-testable.

Hardening over the original page code: every row is validated (a bad row yields an ``error`` message, never a crash
or an unbounded loop), the row count and tree size are capped, and CSV exports neutralise spreadsheet formulas.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import pricing as P

REQUIRED = ("S0", "K", "r", "sigma", "T")
OPTIONAL = ("N", "kind", "american")
MAX_ROWS = 500
MAX_N = 1000
SAMPLE = pd.DataFrame({"S0": [100, 100, 180], "K": [95, 105, 182], "r": [.05, .05, .02], "sigma": [.2, .2, .25],
                       "T": [.25, .25, .5], "N": [100, 100, 100], "kind": ["call", "put", "put"],
                       "american": [False, True, False]})


def _truthy(v) -> bool:
    return str(v).strip().lower() in ("true", "1", "yes", "y")


def validate_columns(df: pd.DataFrame) -> str | None:
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return f"Missing columns: {', '.join(missing)}"
    if len(df) == 0:
        return "The file has no rows."
    if len(df) > MAX_ROWS:
        return f"Max {MAX_ROWS} rows (got {len(df)})."
    return None


def price_table(df: pd.DataFrame) -> pd.DataFrame:
    """Price + delta + vega (per vol-point) for each row; invalid rows get ``price = NaN`` and an ``error``."""
    out = []
    for rec in df.to_dict("records"):
        row = dict(rec)
        try:
            kind = str(rec.get("kind", "call")).strip().lower()
            n = int(rec.get("N", 100) if pd.notna(rec.get("N", 100)) else 100)
            if n > MAX_N:
                raise ValueError(f"N must be <= {MAX_N}")
            am = _truthy(rec.get("american", False))
            args = tuple(float(rec[c]) for c in REQUIRED)         # S0, K, r, sigma, T
            g = P.greeks(*args, n, kind, am)
            row.update(price=g["price"], delta=g["delta"], vega_1pct=g["vega_1pct"], error="")
        except Exception as e:                                    # row-level problem -> reported, not raised
            row.update(price=np.nan, error=str(e)[:120])
        out.append(row)
    return pd.DataFrame(out)


def safe_csv(df: pd.DataFrame) -> str:
    """CSV text in which text cells that could be read as spreadsheet formulas are neutralised (CSV injection)."""
    d = df.copy()
    for c in d.columns:
        if d[c].dtype == object or str(d[c].dtype).startswith("str"):
            d[c] = d[c].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v)
    return d.to_csv(index=False)
