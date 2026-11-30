import os, sys, pathlib
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from utils import assistant as A

HUB = dict(name="Zerodha", country="India", segment="Brokerage", proxy_type="Home-market proxy", ticker="^NSEI", ticker_label="Nifty 50",
           source="Yahoo Finance (free)", demo=False, last=25000.0, vol=0.14, rf=0.042,
           model=dict(kind="call", style="European", K=25000.0, moneyness=1.0, years_label="3-month", price=480.1234, intrinsic=0.0,
                      time_value=480.1234, delta=0.55, gamma=0.0001, vega_1pct=28.0),
           model_args=dict(S0=25000, K=25000, r=.042, sigma=.14, T=.25, N=100, kind="call", american=False))
LLM_ENV = {"LLM_API_KEY": "sk-secret-123", "LLM_PROVIDER": "anthropic"}


def test_declines_advice_even_with_llm():
    with mock.patch.dict(os.environ, LLM_ENV), mock.patch("requests.post") as post:
        ans, mode = A.respond("Should I buy this call?", {})
    assert mode == "rules" and "can't tell you" in ans and not post.called


def test_glossary_and_kb_merge():
    assert "right, but not the obligation" in A.answer_rules("What is an option?")
    a = A.answer_rules("Why is American put > European put?")
    assert "exercised any time" in a and "**put**" in a            # original KB + new glossary together
    assert "Delta" in A.answer_rules("what is delta?")
    assert "marketplace" in A.answer_rules("difference between exchange and broker")


def test_no_false_glossary_triggers():
    out = A.answer_rules("tell me about my computer")             # 'put' inside 'computer' must not fire
    assert "right to **sell**" not in out


def test_page_and_scenario_questions():
    assert "Pick a market" in A.answer_rules("Explain this page", {"page": "Market Hub"})
    s = A.answer_rules("What does my result mean?", {"hub": HUB, "page": "Market Hub"})
    assert "Zerodha" in s and "480.1234" in s and "not investment advice" in s.lower()
    s2 = A.answer_rules("interpret my scenario", {"model_override": HUB["model_args"]})
    assert "call" in s2.lower() and "worth" in s2


def test_demo_data_is_flagged_in_summary():
    h = dict(HUB, demo=True)
    assert "demo (made-up) data" in A.plain_summary({"hub": h})
    assert "No market has been analysed" in A.plain_summary({})


def test_llm_settings_and_request_shape():
    with mock.patch.dict(os.environ, {"LLM_API_KEY": ""}):
        assert A.llm_settings() is None
    with mock.patch.dict(os.environ, LLM_ENV):
        cfg = A.llm_settings()
        assert cfg["provider"] == "anthropic" and cfg["model"]
        fake = mock.Mock(); fake.raise_for_status = lambda: None
        fake.json.return_value = {"content": [{"type": "text", "text": "Hello!"}]}
        hist = [("assistant", "Hi"), ("user", "a"), ("user", "b")]
        with mock.patch("requests.post", return_value=fake) as post:
            ans, mode = A.respond("What is volatility?", {"hub": HUB}, hist)
        assert (ans, mode) == ("Hello!", "ai")
        kw = post.call_args.kwargs
        assert kw["headers"]["x-api-key"] == "sk-secret-123" and "Zerodha" in kw["json"]["system"]
        roles = [m["role"] for m in kw["json"]["messages"]]
        assert roles[0] == "user" and all(x != y for x, y in zip(roles, roles[1:]))


def test_llm_failure_degrades_silently_without_leaking():
    with mock.patch.dict(os.environ, LLM_ENV), mock.patch("requests.post", side_effect=RuntimeError("https://x?key=sk-secret-123")):
        ans, mode = A.respond("What is volatility?", {})
    assert mode == "rules" and "sk-secret-123" not in ans and "Volatility" in ans


def test_openai_compatible_requires_model():
    with mock.patch.dict(os.environ, {"LLM_API_KEY": "k", "LLM_PROVIDER": "openai", "LLM_MODEL": ""}):
        assert A.llm_settings() is None
    with mock.patch.dict(os.environ, {"LLM_API_KEY": "k", "LLM_PROVIDER": "openai", "LLM_MODEL": "m1"}):
        fake = mock.Mock(); fake.raise_for_status = lambda: None
        fake.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        with mock.patch("requests.post", return_value=fake) as post:
            assert A.respond("hello there", {})[0] == "ok"
        assert post.call_args.args[0].endswith("/chat/completions")


def test_input_is_capped():
    with mock.patch.dict(os.environ, {"LLM_API_KEY": ""}):
        assert A.respond("x" * 5000, {})[1] == "rules"
    assert A.respond("   ", {})[1] == "rules"
