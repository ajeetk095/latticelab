"""AI assistant with offline explanations and OpenRouter/NVIDIA fallback."""
from __future__ import annotations

import json
import re

import requests

from . import config, explain as E

MAX_Q_CHARS = 1000
MAX_HISTORY = 8
DEFAULT_MAX_TURNS = 30
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
NVIDIA_URL = "https://integrate.api.nvidia.com/v1/chat/completions"

PAGE_GUIDE = {
    "Home": "A live market snapshot, headline pricing results, project workflow, and quick actions.",
    "Live Simulation": "Manual, CSV batch, and multi-scenario lattice pricing with Greeks and plain-language insights.",
    "Advanced Analytics": "Convergence, strike studies, delta hedging, Asian options, and error distribution.",
    "Ask the Model": "A focused chat with context-aware explanations of prices and Greeks.",
    "Learn & Documentation": "Beginner explanation of lattice methods plus installation, architecture, API, and troubleshooting details.",
    "Research Report & Presentation": "Coursework report, conclusions, corrections, and the project presentation.",
    "About Developer & Contact": "Developer profile, education, skills, and contact form.",
}

GLOSSARY = [
    (("option",), "An option gives the holder the right, but not the obligation, to buy or sell at a fixed strike before or at expiry."),
    (("call",), "A call gains value when the underlying rises above the strike."),
    (("put",), "A put gains value when the underlying falls below the strike."),
    (("strike",), "The strike is the fixed exercise price specified by the option contract."),
    (("spot", "underlying"), "The spot is the current market level of the underlying asset."),
    (("volatility", "sigma",), "Volatility measures annualised uncertainty in the underlying price."),
    (("risk-free", "interest rate"), "The risk-free rate approximates the return used to discount future cash flows."),
    (("delta",), "Delta estimates the option price change per unit change in the underlying."),
    (("gamma",), "Gamma estimates how quickly delta changes as the underlying moves."),
    (("vega",), "Vega estimates the option price change for a one-percentage-point volatility change."),
    (("demo", "synthetic"), "Demo data is deterministic synthetic price data used when a live source is unavailable."),
]

ADVICE_RE = re.compile(r"\b(should i (buy|sell|trade|invest)|which (stock|option) should|will .* (rise|fall)|guaranteed)\b", re.I)


def _match(question: str, terms) -> bool:
    return any(re.search(rf"(?<![a-z]){re.escape(term)}", question) for term in terms)


def model_ctx(context: dict):
    override = context.get("model_override")
    if override:
        return override
    market = context.get("hub") or {}
    if market.get("model_args"):
        return market["model_args"]
    inputs = context.get("sidebar_inputs")
    if inputs:
        return dict(S0=inputs["S0"], K=inputs["K"], r=inputs["r"], sigma=inputs["sigma"], T=inputs["T"], N=inputs["N"], kind="call", american=False)
    return None


def answer_rules(question: str, context: dict | None = None) -> str:
    context = context or {}
    question_l = question.lower().strip()
    if ADVICE_RE.search(question_l):
        return "I can’t provide trading or investment advice. I can explain delta, volatility, moneyness, payoff, or the assumptions behind this result."
    if "this page" in question_l or "explain page" in question_l:
        page = context.get("page", "")
        return PAGE_GUIDE.get(page, "Choose a workspace page, set the inputs, and run the model.")
    if context.get("hub"):
        hub = context["hub"]
        if any(word in question_l for word in ("result", "number", "price", "explain", "interpret", "mean")):
            model = hub.get("model") or {}
            source = "synthetic demo data" if hub.get("demo") else f"live data from {hub.get('source', 'the selected source')}"
            answer = [
                f"The selected market is **{hub.get('name', 'the selected market')}** using {source}.",
                f"The latest level is **{hub.get('last', 'n/a')}** and annualised realised volatility is **{hub.get('vol', 0):.1%}**." if isinstance(hub.get("vol"), (int, float)) else "",
            ]
            if model:
                answer.append(
                    f"The model fair value for the {model.get('style', 'European')} {model.get('kind', 'call')} "
                    f"with strike {model.get('K', 'n/a')} is **{model.get('price', 'n/a')}**."
                )
                answer.append(
                    f"Delta is {model.get('delta', 'n/a'):+.2f} and Vega is {model.get('vega_1pct', 'n/a'):.3f} per 1-vol-point."
                )
            answer.append("These are educational model results, not investment advice.")
            return "\n\n".join(item for item in answer if item)

    hits = [text for terms, text in GLOSSARY if _match(question_l, terms)]
    if hits:
        return "\n\n".join(hits[:3])
    try:
        technical = E.ask(question, model_ctx(context), context.get("page"))
        if technical:
            return technical
    except Exception:
        pass
    return "I can explain option types, strikes, spot, volatility, risk-free rates, lattice methods, delta, gamma, Vega, or your current screen."


SYSTEM_PROMPT = """You are LatticeLab’s friendly quantitative assistant. Explain in clear, short language. Use only the JSON context supplied. Never invent prices or market data. Never provide investment advice or forecasts. Identify demo data clearly and do not claim proxies are the firm’s own feed. If context is missing, say so. Keep answers under 180 words.
"""


def llm_settings() -> list[dict]:
    providers = []
    openrouter_key = config.get("openrouter", "api_key")
    if openrouter_key:
        providers.append({
            "name": "OpenRouter",
            "url": OPENROUTER_URL,
            "key": openrouter_key,
            "model": config.get("openrouter", "model", "openrouter/free"),
        })
    nvidia_key = config.get("nvidia", "api_key")
    if nvidia_key:
        providers.append({
            "name": "NVIDIA NIM",
            "url": NVIDIA_URL,
            "key": nvidia_key,
            "model": config.get("nvidia", "model", "meta/llama-3.1-70b-instruct"),
        })
    return providers


def _messages(history, question: str, context: dict) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "system", "content": "CONTEXT:\n" + json.dumps(context, default=str)[:6000]}]
    for role, text in list(history)[-MAX_HISTORY:]:
        messages.append({"role": "user" if role == "user" else "assistant", "content": str(text)[:MAX_Q_CHARS]})
    messages.append({"role": "user", "content": question})
    return messages


def call_llm(question: str, context: dict, history=()) -> tuple[str, str]:
    last_error = None
    for provider in llm_settings():
        try:
            headers = {
                "Authorization": f"Bearer {provider['key']}",
                "Content-Type": "application/json",
            }
            if provider["name"] == "OpenRouter":
                headers["HTTP-Referer"] = "https://github.com/ajeetk095/latticelab"
                headers["X-Title"] = "LatticeLab"
            response = requests.post(
                provider["url"],
                headers=headers,
                timeout=40,
                json={"model": provider["model"], "temperature": 0.35, "max_tokens": 700,
                      "messages": _messages(history, question, context)},
            )
            if response.status_code in (401, 402, 403, 429, 500, 502, 503, 504):
                last_error = f"{provider['name']} unavailable (HTTP {response.status_code})"
                continue
            response.raise_for_status()
            payload = response.json()
            text = (((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            if text:
                return text, provider["name"]
            last_error = f"{provider['name']} returned an empty response"
        except Exception:
            last_error = f"{provider['name']} request failed"
    raise RuntimeError(last_error or "No AI provider is available")


def respond(question: str, context: dict | None = None, history=()) -> tuple[str, str]:
    question = (question or "").strip()[:MAX_Q_CHARS]
    context = context or {}
    if not question:
        return "Ask a question about the page or pricing result.", "rules"
    if not ADVICE_RE.search(question):
        try:
            answer, provider = call_llm(question, context, history)
            return answer, provider
        except Exception:
            pass
    return answer_rules(question, context), "rules"


def build_context(page: str, state: dict) -> dict:
    context = {"page": page, "page_guide": PAGE_GUIDE.get(page, "")}
    if state.get("_ai_ctx", {}).get("hub"):
        context["hub"] = state["_ai_ctx"]["hub"]
    if state.get("_last_inputs"):
        context["sidebar_inputs"] = state["_last_inputs"]
    return context


def set_context(key: str, value: dict) -> None:
    import streamlit as st
    st.session_state.setdefault("_ai_ctx", {})[key] = value


def render_sidebar(page_title: str) -> None:
    import streamlit as st

    with st.sidebar:
        with st.expander("AI Assistant", expanded=False):
            providers = llm_settings()
            provider_label = "OpenRouter → NVIDIA → offline" if len(providers) == 2 else (providers[0]["name"] if providers else "Offline guide")
            st.caption(f"{provider_label} · context-aware")
            chat = st.session_state.setdefault("ll_chat", [("assistant", "Hi! Ask about the model, the market, or the numbers on this page.")])
            quick = None
            c1, c2 = st.columns(2)
            if c1.button("Explain page", use_container_width=True, key="ll_q_page"):
                quick = "Explain this page"
            if c2.button("Explain result", use_container_width=True, key="ll_q_result"):
                quick = "Explain my current result"
            with st.form("ll_chat_form", clear_on_submit=True):
                typed = st.text_input("Question", max_chars=MAX_Q_CHARS, label_visibility="collapsed")
                sent = st.form_submit_button("Ask", use_container_width=True)
            if st.button("Clear chat", use_container_width=True, key="ll_clear"):
                st.session_state.pop("ll_chat", None)
                st.rerun()
            question = quick or (typed.strip() if sent and typed.strip() else None)
            if question:
                with st.spinner("Analysing…"):
                    answer, mode = respond(question, build_context(page_title, st.session_state), chat)
                chat = chat + [("user", question), ("assistant", answer)]
                st.session_state["ll_chat"] = chat[-12:]
            for role, text in chat[-6:]:
                with st.chat_message(role):
                    st.markdown(text)
