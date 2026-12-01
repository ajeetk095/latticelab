"""LatticeLab – unified Streamlit entry point and navigation."""
import streamlit as st

from utils import assistant, ui

st.set_page_config(
    page_title="LatticeLab — Option Pricing Workbench",
    page_icon="◫",
    layout="wide",
    initial_sidebar_state="expanded",
)
ui.setup()

pages = {
    "Workspace": [
        st.Page("pages/1_Home.py", title="Home", icon="🏠", default=True),
        st.Page("pages/2_Live_Simulation.py", title="Live Simulation", icon="🧪"),
        st.Page("pages/11_Analytics.py", title="Advanced Analytics", icon="📊"),
        st.Page("pages/12_Ask_the_Model.py", title="Ask the Model", icon="✨"),
    ],
    "Research & Learning": [
        st.Page("pages/5_Learn.py", title="Learn & Documentation", icon="🎓"),
        st.Page("pages/6_Research_Report.py", title="Research Report & Presentation", icon="📄"),
    ],
    "Project": [
        st.Page("pages/8_About_Developer.py", title="About Developer & Contact", icon="👤"),
    ],
}

nav = st.navigation(pages, position="sidebar")
with st.sidebar:
    st.markdown("<div class='sidebar-brand'>LatticeLab</div>", unsafe_allow_html=True)
    st.caption("Option pricing workbench · MScFE 620 · Group 9450")
assistant.render_sidebar(nav.title)
nav.run()
