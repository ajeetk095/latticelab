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
nav.run()
ui.footer()
