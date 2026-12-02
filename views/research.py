"""Research - the original coursework report, its conclusions and the presentation, in one place."""
import streamlit as st

from utils import ui

ui.page_header("Research", "Group 9450 – MScFE 620 Derivative Pricing, Group Work Project #1.")
REPORT = ui.ROOT / "reports" / "GPW1_9450_Report.pdf"
BRIEF = ui.ROOT / "documentation" / "Assignment_Brief.pdf"
PPTX, PDF = ui.ROOT / "ppt" / "LatticeLab_Presentation.pptx", ui.ROOT / "ppt" / "LatticeLab_Presentation.pdf"

with st.popover("Downloads", icon=":material/download:"):
    for path, label, mime in ((REPORT, "Report (PDF)", "application/pdf"), (BRIEF, "Assignment brief (PDF)", "application/pdf"),
                              (PPTX, "Presentation (PPTX)", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
                              (PDF, "Presentation (PDF)", "application/pdf")):
        if path.exists():
            st.download_button(label, path.read_bytes(), path.name, mime, width="stretch", key=f"dl_{path.name}")
        elif path == PPTX:
            st.warning("Run `python ppt/build_ppt.py` to generate the deck.")

view = ui.sections(["Summary", "Conclusions & recommendations", "Full report", "Presentation"], "rs_view")

if view == "Summary":
    st.markdown("""**Scope.** European and American options priced with CRR binomial and Boyle trinomial trees; put–call parity checks;
Delta and Vega; dynamic delta hedging; and an Asian option.

**Reference run** (S₀=K=100, r=5 %, σ=20 %, T=0.25, N=100): European call **4.6050**, put **3.3628**; Delta call **0.5693**, put **−0.4307**; Vega ≈ **19.62** per 1.00 of volatility (0.196 per vol-point).
American calls for K = 90…110: 11.67, 7.72, 4.61, 2.49, 1.19. American puts: 0.56, 1.58, 3.47, 6.43, 10.33.""")
elif view == "Conclusions & recommendations":
    st.markdown("""**Conclusions**
- Lattice prices converge to Black–Scholes as N grows (binomial N=100 error ≈ 0.01).
- European put–call parity holds to machine precision; for American options only inequality bounds apply.
- American puts carry an early-exercise premium (3.47 vs 3.36 ATM), American calls on non-dividend stock do not.
- Delta hedging neutralises first-order risk; residual P&L stems from gamma and discrete rebalancing.
- Asian options are cheaper than vanilla because averaging lowers effective volatility.

**Recommendations**
- Use N ≥ 100 (≥ 200 for high σ); prefer trinomial for smoother convergence.
- Rebalance hedges more often or add gamma/vega hedges for larger P&L stability.
- Price Asian options with control-variate Monte Carlo and report standard errors.

**Corrections made in this app vs. the submitted materials** (see Learn → Documentation → Audit): the notebook's trinomial-European function
under-priced the ATM call (3.81 vs 4.61); the Asian put of 35.09 and the 3-step hedging table were not valid/real results; the Vega is
now also shown per 1 vol-point.""")
elif view == "Full report":
    ui.pdf_viewer(REPORT)
    st.caption("If the viewer is blocked by your browser, use Downloads above.")
else:
    st.markdown("A 15-slide deck generated from the project (Problem → Data → Method → Results → Roadmap).")
    if PDF.exists():
        ui.pdf_viewer(PDF, 560)
    else:
        st.info("Presentation PDF not found – run `python ppt/build_ppt.py`.")
