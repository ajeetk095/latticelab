"""Developer profile and contact form, combined while retaining the original pages."""
import base64
import runpy
from pathlib import Path
import streamlit as st
from utils import ui

ROOT = Path(__file__).resolve().parents[1]
ui.hero("👋 About & Contact", "Meet the developer, explore the project journey, or get in touch.")
photo = ROOT / "assets" / "ajeet_img.png"
if photo.exists():
    encoded = base64.b64encode(photo.read_bytes()).decode("ascii")
    st.markdown(f'<div class="profile-wrap"><img class="profile-photo" src="data:image/png;base64,{encoded}" alt="Ajeet Kumar, LatticeLab developer"></div>', unsafe_allow_html=True)
for tab, source in zip(st.tabs(["👤 Developer profile", "✉️ Contact"]), ("8_About_Developer.py", "9_Contact.py")):
    with tab:
        runpy.run_path(str(ROOT / "pages" / source), run_name="__main__")
