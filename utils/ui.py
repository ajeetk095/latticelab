"""Shared visual system for LatticeLab."""
from __future__ import annotations

import base64
import html as _html
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "LatticeLab"
TAGLINE = "Price the uncertainty. Explain the risk."
PROJECT_TITLE = "Option Pricing with Binomial and Trinomial Trees, Put–Call Parity, Delta Hedging and Asian Options"
DEV = {
    "name": "Ajeet Kumar",
    "email": "ajeetk095@gmail.com",
    "linkedin": "https://www.linkedin.com/in/ajeetk095",
    "github": "https://github.com/ajeetk095",
}
DISCLAIMER = (
    "This application is for educational and research purposes only. Its prices, analyses, and insights "
    "are not investment, trading, legal, or professional advice. Consult a qualified professional before "
    "making financial decisions."
)

ACCENT = "#5B5FEF"
ACCENT2 = "#00B8A9"
WARN = "#F59E0B"
DANGER = "#E11D48"
PALETTE = [ACCENT, ACCENT2, WARN, "#EC4899", "#38BDF8", "#22C55E"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Manrope:wght@700;800&display=swap');
:root {{ --ll-accent:{ACCENT}; --ll-accent2:{ACCENT2}; --ll-bg:#f6f8fc; --ll-ink:#15213a; }}
html, body, [class*="st-"] {{ font-family:'Inter',sans-serif; }}
.stApp {{ background:linear-gradient(180deg,#fbfcff 0%,#f6f8fc 100%); }}
[data-testid="stSidebar"] {{ background:#111827 !important; border-right:0; }}
[data-testid="stSidebar"] * {{ color:#e8edf7 !important; }}
[data-testid="stSidebar"] div[data-testid="stExpander"] {{ border:1px solid rgba(255,255,255,.12); border-radius:12px; background:rgba(255,255,255,.04); }}
[data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea {{ color:#15213a !important; }}
.block-container {{ max-width:1320px; padding-top:1.7rem; padding-bottom:3rem; }}
.sidebar-brand {{ font-family:'Manrope',sans-serif; font-size:1.45rem; font-weight:800; letter-spacing:-.04em; margin:.15rem 0 .15rem; }}
.hero {{ position:relative; overflow:hidden; padding:2rem 2.2rem; border-radius:22px; color:#fff;
  background:linear-gradient(125deg,#172554 0%,{ACCENT} 58%,#0797A9 110%); margin-bottom:1.25rem;
  box-shadow:0 16px 40px rgba(57,65,160,.16); }}
.hero:after {{ content:''; position:absolute; width:260px;height:260px;border-radius:50%;right:-100px;top:-140px;
  background:radial-gradient(circle,rgba(255,255,255,.24),rgba(255,255,255,0) 68%); }}
.hero h1 {{ font-family:'Manrope',sans-serif; font-size:clamp(2rem,4vw,3.25rem); line-height:1.02; letter-spacing:-.045em; margin:0 0 .55rem; color:#fff; }}
.hero p {{ max-width:760px; margin:.15rem 0; color:rgba(255,255,255,.92) !important; font-size:1.02rem; }}
.hero .tagline {{ display:inline-block; margin-top:.85rem; padding:.38rem .72rem; border:1px solid rgba(255,255,255,.25);
  background:rgba(255,255,255,.12); border-radius:999px; font-size:.78rem; font-weight:700; }}
.kpi {{ height:100%; padding:1.05rem 1.12rem; border:1px solid #e3e8f2; border-radius:16px;
  background:rgba(255,255,255,.92); box-shadow:0 6px 20px rgba(24,39,75,.055); transition:.18s ease; }}
.kpi:hover {{ transform:translateY(-2px); border-color:#cfd5fa; box-shadow:0 12px 26px rgba(57,65,160,.10); }}
.kpi .l {{ color:#68758b; font-size:.72rem; font-weight:700; letter-spacing:.055em; text-transform:uppercase; }}
.kpi .v {{ color:var(--ll-ink); font-family:'Manrope',sans-serif; font-size:1.55rem; font-weight:800; letter-spacing:-.035em; margin:.22rem 0; }}
.kpi .s {{ color:#7b8699; font-size:.78rem; }}
.card {{ height:100%; border:1px solid #e3e8f2; border-radius:16px; background:#fff; padding:1.15rem 1.2rem;
  box-shadow:0 6px 20px rgba(24,39,75,.045); }}
.card h3 {{ font-size:1rem; margin:0 0 .5rem; }}
.card p {{ color:#667085; line-height:1.55; }}
.status {{ display:inline-flex;align-items:center;gap:.42rem;border-radius:999px;padding:.35rem .68rem;font-size:.75rem;font-weight:700;border:1px solid #dfe5ef;background:#fff;color:#44526a; }}
.status.live {{ color:#087f5b;background:#ecfdf5;border-color:#bbf7d0; }}
.status.demo {{ color:#9a6700;background:#fffbeb;border-color:#fde68a; }}
.status.error {{ color:#be123c;background:#fff1f2;border-color:#fecdd3; }}
.insight {{ border-left:4px solid {ACCENT2}; background:#effcf8; border-radius:10px; padding:.75rem .9rem; margin:.55rem 0; color:#1f3d37; }}
.warning-card {{ border-left:4px solid {WARN}; background:#fffbeb; border-radius:10px; padding:.75rem .9rem; margin:.55rem 0; }}
.disclaimer {{ border:1px solid #f5d7a1; background:#fffaf0; border-left:4px solid {WARN}; border-radius:12px; padding:.85rem 1rem; font-size:.78rem; color:#6b5a3a; margin-top:1.3rem; }}
.profile-ring {{ width:164px;height:164px;border-radius:50%;object-fit:cover;border:5px solid #fff;box-shadow:0 12px 32px rgba(15,23,42,.18); }}
.stButton>button,.stDownloadButton>button,.stLinkButton>a {{ border-radius:10px!important;font-weight:700!important;min-height:2.55rem;transition:.15s ease; }}
.stButton>button:hover,.stDownloadButton>button:hover,.stLinkButton>a:hover {{ transform:translateY(-1px); box-shadow:0 8px 18px rgba(91,95,239,.12); }}
button[kind="primary"] {{ background:{ACCENT}!important;border:0!important;color:#fff!important; }}
[data-testid="stTabs"] [role="tab"] {{ border-radius:9px 9px 0 0; font-weight:700; }}
[data-testid="stDataFrame"] {{ border:1px solid #e4e8f0;border-radius:12px;overflow:hidden; }}
[data-testid="stMetric"] {{ border:1px solid #e4e8f0;border-radius:14px;padding:.75rem;background:#fff; }}
@media(max-width:700px){{.block-container{{padding-left:.8rem;padding-right:.8rem}}.hero{{padding:1.45rem}}}}
</style>
"""


def setup() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, eyebrow: str = "", tagline: str = "") -> None:
    tag = f'<div class="tagline">{_html.escape(tagline)}</div>' if tagline else ""
    eye = f'<div style="font-size:.74rem;text-transform:uppercase;letter-spacing:.13em;font-weight:800;margin-bottom:.55rem">{_html.escape(eyebrow)}</div>' if eyebrow else ""
    st.markdown(f'<div class="hero">{eye}<h1>{_html.escape(title)}</h1><p>{_html.escape(subtitle)}</p>{tag}</div>', unsafe_allow_html=True)


def kpi(col, label: str, value: str, sub: str = "") -> None:
    col.markdown(f'<div class="kpi"><div class="l">{_html.escape(label)}</div><div class="v">{_html.escape(value)}</div><div class="s">{_html.escape(sub)}</div></div>', unsafe_allow_html=True)


def card(col, title: str, body: str) -> None:
    col.markdown(f'<div class="card"><h3>{_html.escape(title)}</h3><p>{body}</p></div>', unsafe_allow_html=True)


def status(text: str, kind: str = "") -> None:
    st.markdown(f'<span class="status {kind}">{_html.escape(text)}</span>', unsafe_allow_html=True)


def insight(text: str) -> None:
    st.markdown(f'<div class="insight">{text}</div>', unsafe_allow_html=True)


def disclaimer() -> None:
    st.markdown(f'<div class="disclaimer"><b>Educational Disclaimer.</b> {DISCLAIMER}</div>', unsafe_allow_html=True)


def pdf_viewer(path: Path, height: int = 720) -> None:
    if not path.exists():
        st.warning(f"File not found: {path.name}")
        return
    data = base64.b64encode(path.read_bytes()).decode()
    st.markdown(f'<iframe src="data:application/pdf;base64,{data}" width="100%" height="{height}" style="border:1px solid #e2e8f0;border-radius:12px"></iframe>', unsafe_allow_html=True)


def param_sidebar(prefix: str = "model", defaults: dict | None = None, show_n: bool = True) -> tuple:
    d = {"S0": 100.0, "K": 100.0, "r": 5.0, "sigma": 20.0, "T": 0.25, "N": 100}
    if defaults:
        d.update(defaults)
    with st.sidebar:
        st.markdown("### Pricing inputs")
        S0 = st.number_input("Spot price S₀", 1.0, 10000.0, float(d["S0"]), 1.0, key=f"{prefix}_S0")
        K = st.number_input("Strike price K", 1.0, 10000.0, float(d["K"]), 1.0, key=f"{prefix}_K")
        r = st.slider("Risk-free rate r (%)", 0.0, 15.0, float(d["r"]), 0.25, key=f"{prefix}_r") / 100
        sigma = st.slider("Volatility σ (%)", 1.0, 120.0, float(d["sigma"]), 1.0, key=f"{prefix}_sigma") / 100
        T = st.slider("Maturity T (years)", 0.05, 5.0, float(d["T"]), 0.05, key=f"{prefix}_T")
        N = st.slider("Lattice steps", 3, 500, int(d["N"]), 1, key=f"{prefix}_N") if show_n else int(d["N"])
    st.session_state["_last_inputs"] = {"S0": S0, "K": K, "r": r, "sigma": sigma, "T": T, "N": N}
    return S0, K, r, sigma, T, N


def fmt(value, digits: int = 4) -> str:
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "n/a"


def section(title: str, subtitle: str = "") -> None:
    st.markdown(f"### {title}")
    if subtitle:
        st.caption(subtitle)
