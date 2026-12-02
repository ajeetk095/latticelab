import numpy as np
import pandas as pd

from utils import batch


def test_sample_prices_and_columns():
    out = batch.price_table(batch.SAMPLE)
    assert (out["error"] == "").all() and out["price"].notna().all()
    assert out.loc[0, "price"] > 0


def test_bad_rows_are_reported_not_raised():
    df = pd.DataFrame({"S0": [100, -5, 100], "K": [100, 100, 100], "r": [.05] * 3, "sigma": [.2, .2, .2], "T": [.25] * 3,
                       "N": [100, 100, 10**6]})
    out = batch.price_table(df)
    assert out.loc[0, "error"] == "" and np.isnan(out.loc[1, "price"]) and np.isnan(out.loc[2, "price"])
    assert "N must be" in out.loc[2, "error"]


def test_validate_columns_and_row_cap():
    assert "Missing" in batch.validate_columns(pd.DataFrame({"S0": [1]}))
    assert batch.validate_columns(pd.DataFrame({c: [1] * (batch.MAX_ROWS + 1) for c in batch.REQUIRED}))
    assert batch.validate_columns(batch.SAMPLE) is None


def test_csv_formula_injection_neutralised():
    df = pd.DataFrame({"kind": ["=HYPERLINK(\"x\")", "+1", "call"], "v": [1, 2, 3]})
    text = batch.safe_csv(df)
    assert "'=HYPERLINK" in text and "'+1" in text and "\ncall," in text
