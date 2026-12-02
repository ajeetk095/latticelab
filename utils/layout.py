"""Small, global CSS overrides for readable, responsive Streamlit pages."""
import streamlit as st


CSS = """
<style>
/* Keep page content readable at all widths and prevent long labels from colliding. */
:root { --ll-radius: 14px; }
html, body, [data-testid="stAppViewContainer"] {
    line-height: 1.55;
    text-size-adjust: 100%;
}
[data-testid="stMainBlockContainer"] {
    width: 100%;
    max-width: 1440px;
    padding-top: clamp(1rem, 3vw, 2rem);
    padding-bottom: 3rem;
}
[data-testid="stMarkdownContainer"], [data-testid="stText"],
[data-testid="stCaptionContainer"], [data-testid="stAlert"] {
    overflow-wrap: anywhere;
    word-break: normal;
}
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li {
    line-height: 1.65;
}
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 {
    line-height: 1.25;
    overflow-wrap: anywhere;
    margin-top: 1.15em;
    margin-bottom: .55em;
}
[data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] {
    min-width: 0;
}
[data-testid="stHorizontalBlock"] {
    align-items: stretch;
    gap: clamp(.55rem, 1.4vw, 1rem);
}
[data-testid="stMetric"] {
    min-width: 0;
    padding: .8rem;
    border: 1px solid rgba(128, 128, 160, .22);
    border-radius: var(--ll-radius);
    background: rgba(128, 128, 160, .045);
}
[data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
    overflow-wrap: anywhere;
    word-break: break-word;
}
[data-testid="stTabs"] [role="tablist"] {
    flex-wrap: wrap;
    gap: .3rem;
    border-bottom: 1px solid rgba(128, 128, 160, .22);
}
[data-testid="stTabs"] button[role="tab"] {
    min-height: 2.7rem;
    white-space: normal;
    line-height: 1.3;
    padding: .45rem .8rem;
}
[data-testid="stDataFrame"], [data-testid="stTable"] {
    max-width: 100%;
    overflow-x: auto;
}
[data-testid="stButton"] button,
[data-testid="stDownloadButton"] button,
[data-testid="stLinkButton"] a {
    min-height: 2.65rem;
    height: auto;
    white-space: normal;
    overflow-wrap: anywhere;
    line-height: 1.3;
    border-radius: 10px;
    transition: filter .15s ease, transform .15s ease;
}
[data-testid="stButton"] button:hover,
[data-testid="stDownloadButton"] button:hover,
[data-testid="stLinkButton"] a:hover {
    filter: brightness(1.05);
    transform: translateY(-1px);
}
[data-testid="stExpander"] {
    border-radius: 12px;
}
[data-testid="stPlotlyChart"] {
    min-width: 0;
    overflow: hidden;
}
[data-testid="stSidebar"] {
    min-width: 0;
}
@media (max-width: 900px) {
    [data-testid="stMainBlockContainer"] { padding-left: 1rem; padding-right: 1rem; }
    [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
    [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        min-width: min(100%, 240px) !important;
        flex: 1 1 240px !important;
    }
}
@media (max-width: 600px) {
    [data-testid="stMainBlockContainer"] { padding-left: .75rem; padding-right: .75rem; }
    [data-testid="stTabs"] button[role="tab"] { font-size: .88rem; }
}
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { scroll-behavior: auto !important; transition: none !important; }
}
</style>
"""


def apply_global_layout() -> None:
    """Apply after the shared theme so these layout safeguards win consistently."""
    st.markdown(CSS, unsafe_allow_html=True)
