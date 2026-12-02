"""Keep the complete simulation, explainability and market-data experiences together."""
import runpy
from pathlib import Path
import streamlit as st
from utils import ui

ROOT = Path(__file__).resolve().parents[1]
ui.hero("📈 Live Simulation & Market Studio", "One workspace for market context, real-time data, pricing scenarios and model explainability.")
tabs = st.tabs(["🧪 Simulate & compare", "🌍 Market Hub", "📡 Market data", "🔍 Explainability"])
for tab, source in zip(tabs, ("2_Live_Simulation.py", "13_Market_Hub.py", "4_Real_Time_Data.py", "3_Explainability.py")):
    with tab:
        runpy.run_path(str(ROOT / "pages" / source), run_name="__main__")
