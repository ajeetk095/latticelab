import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from utils import registry as R


def test_registry_has_100_entries_30_exchanges_70_brokers():
    df = R.load()
    assert len(df) == 100
    assert (df.segment == "Exchange").sum() == 30 and (df.segment == "Brokerage").sum() == 70
    assert sorted(df.id) == list(range(1, 101))
    assert set(df[df.id <= 30].segment) == {"Exchange"} and set(df[df.id > 30].segment) == {"Brokerage"}


def test_every_row_is_usable():
    df = R.load()
    assert (df.country.str.len() > 0).all() and (df.name.str.len() > 0).all()
    unmapped = df[df.ticker == ""]
    assert list(unmapped.id) == [17]                       # only MOEX is intentionally unmapped
    assert not df.ticker.str.contains(r"\s").any()


def test_filters_and_cascade():
    df = R.load()
    assert "India" in R.countries(df, "Exchanges") and "USA" in R.countries(df, "Brokerage firms")
    ex_in = R.filter_entities(df, "Exchanges", "India")
    assert set(ex_in.name) >= {"National Stock Exchange of India", "Bombay Stock Exchange", "Multi Commodity Exchange of India"}
    assert set(R.filter_entities(df, "All", "All countries").id) == set(df.id)
    assert R.filter_entities(df, "Exchanges", "Argentina").iloc[0]["short"] == "MATba ROFEX"
    assert R.filter_entities(df, "Brokerage firms", "Argentina").empty   # stale-selection case the UI must survive


def test_lookup_and_label():
    df = R.load()
    row = R.get(df, 54)
    assert row["short"] == "Alpaca" and row["connector"] == "alpaca"
    assert R.label(row).startswith("#54 ·")
