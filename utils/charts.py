"""One consistent Plotly look for every chart (no per-page styling, no titles baked into the figure).

Titles belong above the chart (``st.markdown``/``ui.section``) so they stay readable in light and dark mode and
do not eat vertical space inside the figure.  Colours are explicit so the Streamlit theme never recolours a trace.
"""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

ACCENT, ACCENT2, WARN, GOLD, BLUE, GREEN = "#6C5CE7", "#00B8B3", "#E8618C", "#E0A526", "#2F80ED", "#2EB67D"
PALETTE = [ACCENT, ACCENT2, WARN, GOLD, BLUE, GREEN]
CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"], "responsive": True}
GRID = "rgba(128,128,160,.18)"


def style(fig: go.Figure, height: int = 340, legend: bool = False, x: str | None = None, y: str | None = None,
          hover: str = "x unified") -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(t=12, r=12, b=8, l=8), hovermode=hover, showlegend=legend,
        legend=dict(orientation="h", y=1.08, x=0, title_text=""),
        xaxis=dict(title=x, gridcolor=GRID, zeroline=False), yaxis=dict(title=y, gridcolor=GRID, zeroline=False),
        colorway=PALETTE, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def show(fig: go.Figure, alt: str | None = None, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", config=CONFIG, alt=alt, key=key)


def line(x, y, name="", color=ACCENT, width=2.5, dash=None, fill=None) -> go.Scatter:
    return go.Scatter(x=x, y=y, name=name, mode="lines", line=dict(color=color, width=width, dash=dash),
                      fill=fill, fillcolor="rgba(108,92,231,.10)" if fill else None)
