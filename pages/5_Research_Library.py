"""Combine the original report and presentation without removing their source pages."""
import runpy
from pathlib import Path
import streamlit as st
from utils import ui

ROOT = Path(__file__).resolve().parents[1]
ui.hero("📚 Research Library", "Coursework findings, full report, conclusions and presentation materials in one place.")
for tab, source in zip(st.tabs(["📄 Research report", "🎞️ Presentation"]), ("6_Research_Report.py", "7_Presentation.py")):
    with tab:
        runpy.run_path(str(ROOT / "pages" / source), run_name="__main__")
