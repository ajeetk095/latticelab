"""Ask - plain-language Q&A about the model and the current scenario (AI providers with an offline rules fallback)."""
import streamlit as st

from utils import assistant, state, ui

ui.page_header("Ask", "Plain-language answers about the pricing model and your scenario.")
with st.expander("Scenario the assistant can see", expanded=False):
    scn = state.scenario_bar()
ctx = dict(S0=scn["S0"], K=scn["K"], r=scn["r"], sigma=scn["sigma"], T=scn["T"], N=scn["N"], kind=scn["kind"],
           american=scn["style"] == "American")
chain = assistant.ai_providers()
st.caption(("🟢 " if chain else "⚪ ") + assistant.mode_label()
           + ("" if chain else " – add an OpenRouter, NVIDIA or [llm] key to switch on AI answers"))

chat = st.session_state.setdefault("chat", [("assistant", "Hi! Ask about delta, vega, parity, trees, Asian options, hedging – "
                                                          "or say **'interpret my scenario'**.")])


def _ask(q: str):
    with st.spinner("Thinking…"):
        ans, _mode = assistant.respond(q, {"page": "Ask", "model_override": ctx}, chat)
    st.session_state["chat"] = (chat + [("user", q), ("assistant", ans)])[-60:]


c = st.columns(4)
for i, q in enumerate(["What is delta?", "Interpret my scenario", "Why is American put > European put?", "How does hedging work?"]):
    if c[i].button(q, width="stretch", key=f"ask_q{i}"):
        _ask(q)
        st.rerun()
for role, msg in chat:
    with st.chat_message(role):
        st.markdown(msg)
if q := st.chat_input("Ask something…"):
    _ask(q)
    st.rerun()
