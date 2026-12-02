"""Market / firm registry (the 30 exchanges + 70 brokerage firms from the project list).

Source of truth: ``data/markets_registry.csv`` - edit that file to add/rename/re-map entries; no code change needed.
Pure pandas (no Streamlit) so it is unit-testable.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PATH = ROOT / "data" / "markets_registry.csv"
SEGMENTS = {"All": None, "Exchanges": "Exchange", "Brokerage firms": "Brokerage"}
REQUIRED_COLS = ["id", "segment", "name", "country", "ticker", "connector"]


@lru_cache(maxsize=1)
def _load() -> pd.DataFrame:
    df = pd.read_csv(PATH, keep_default_na=False, dtype=str)
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"{PATH.name} is missing columns: {missing}")
    df["id"] = df["id"].astype(int)
    if "rank" in df.columns:
        df["rank"] = pd.to_numeric(df["rank"], errors="coerce").fillna(df["id"]).astype(int)
    if df["id"].duplicated().any():
        raise ValueError("Duplicate ids in markets_registry.csv")
    return df.sort_values("id").reset_index(drop=True)


def load() -> pd.DataFrame:
    return _load().copy()


def countries(df: pd.DataFrame, segment: str = "All") -> list[str]:
    seg = SEGMENTS.get(segment)
    d = df if seg is None else df[df["segment"] == seg]
    return sorted(d["country"].unique())


def filter_entities(df: pd.DataFrame, segment: str = "All", country: str = "All countries") -> pd.DataFrame:
    seg = SEGMENTS.get(segment)
    d = df if seg is None else df[df["segment"] == seg]
    if country and country != "All countries":
        d = d[d["country"] == country]
    return d.sort_values("id")


def label(row) -> str:
    return f"#{int(row['id'])} · {row['name']} — {row['country']}"


def get(df: pd.DataFrame, entity_id: int) -> dict:
    hit = df[df["id"] == int(entity_id)]
    if hit.empty:
        raise KeyError(entity_id)
    return hit.iloc[0].to_dict()
