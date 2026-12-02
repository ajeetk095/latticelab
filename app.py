<<<<<<< HEAD
"""LatticeLab - app shell: page config, one stylesheet, grouped navigation, sidebar assistant, footer.

Each page is a script in ``views/``; Streamlit executes only the selected one, so nothing runs in the background.
"""
import streamlit as st

from utils import assistant, ui

st.set_page_config(page_title=f"{ui.APP_NAME} · Option pricing", page_icon="🌳", layout="wide",
                   initial_sidebar_state="auto",
                   menu_items={"About": f"{ui.APP_NAME} v{ui.VERSION} – {ui.TAGLINE}"})
ui.setup()
st.logo(str(ui.ROOT / "assets" / "logo.svg"), size="large")

nav = st.navigation({
    "Explore": [st.Page("views/overview.py", title="Overview", icon=":material/home:", default=True),
                st.Page("views/markets.py", title="Markets", icon=":material/public:")],
    "Model": [st.Page("views/price.py", title="Price", icon=":material/calculate:"),
              st.Page("views/analyze.py", title="Analyze", icon=":material/monitoring:"),
              st.Page("views/ask.py", title="Ask", icon=":material/forum:")],
    "Reference": [st.Page("views/learn.py", title="Learn", icon=":material/school:"),
                  st.Page("views/research.py", title="Research", icon=":material/description:"),
                  st.Page("views/about.py", title="About & Contact", icon=":material/person:")],
})
assistant.render_sidebar(nav.title)
=======
"""LatticeLab — Streamlit application entry point."""
import streamlit as st
from utils import assistant, ui
from utils.layout import apply_global_layout

st.set_page_config(
    page_title="LatticeLab | Explainable Option Pricing",
    page_icon="🌳",
    layout="wide",
    initial_sidebar_state="expanded",
)
ui.setup()
apply_global_layout()

pages = {
    "Workspace": [
        st.Page("pages/1_Home.py", title="Market Overview", icon="🏠", default=True),
        st.Page("pages/2_Live_Market_Studio.py", title="Live Simulation & Markets", icon="📈"),
        # Register the simulation as a first-class page so st.switch_page can navigate to it.
        st.Page("pages/2_Live_Simulation.py", title="Option Simulation", icon="🧪"),
        st.Page("pages/11_Analytics.py", title="Advanced Analytics", icon="📊"),
        st.Page("pages/12_Ask_the_Model.py", title="Ask LatticeLab", icon="🤖"),
    ],
    "Research & Learning": [
        st.Page("pages/5_Research_Library.py", title="Research & Presentation", icon="📚"),
        st.Page("pages/6_Model_Guide.py", title="Model Guide & Documentation", icon="🎓"),
    ],
    "Project": [
        st.Page("pages/7_About_Contact.py", title="About & Contact", icon="👤"),
    ],
}
nav = st.navigation(pages)
with st.sidebar:
    st.caption("🌳 **LatticeLab** · Explainable Derivative Pricing · Educational use only")
    st.divider()
    assistant.render_sidebar(nav.title)
>>>>>>> cd6cb1beac15b47ecf211396834b41ccb4f0f6a8
nav.run()
ui.footer()
