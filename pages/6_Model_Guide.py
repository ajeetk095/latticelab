"""Combine the interactive model lesson and technical documentation."""
import runpy
from pathlib import Path
import streamlit as st
from utils import ui

ROOT = Path(__file__).resolve().parents[1]
ui.hero("🎓 Model Guide & Documentation", "Learn how the lattice works, explore the interactive tree, and find installation, API, audit and deployment notes.")
for tab, source in zip(st.tabs(["🎓 How the model works", "📚 Documentation & operations"]), ("5_Learn.py", "10_Documentation.py")):
    with tab:
        runpy.run_path(str(ROOT / "pages" / source), run_name="__main__")
