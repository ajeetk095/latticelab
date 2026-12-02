# LatticeLab

**See the market. Price the possibility. Understand every risk.**

LatticeLab is an interactive, explainable derivative-pricing application for the MScFE 620 Derivative Pricing Group Work Project #1 (Group 9450). It applies binomial and trinomial lattices, risk measures and market context to European and American options. The pricing engine is quantitative/numerical; it is not a trained machine-learning model and is not investment advice.

## Product experience
- **Market Overview:** latest observation, data provenance and observation date, model-derived three-month ATM call/put results, Black–Scholes comparison, volatility and simulation shortcuts.
- **Live Simulation & Market Studio:** manual, batch and multi-scenario simulations combined with market hub, real-time history and exact Shapley/sensitivity explainability.
- **Research Library:** report, conclusions, full report viewer and presentation downloads.
- **Model Guide & Documentation:** interactive model lesson, installation, operational notes, audit, data-source details and deployment.
- **About & Contact:** developer profile, circular profile photo, biography and contact form.
- **AI assistant:** contextual answers from OpenRouter with NVIDIA NIM fallback when the primary provider is unavailable, rate-limited or out of quota; local rules-based explanation remains available without credentials.

All original pages and assets are retained as source, and consolidated navigation presents each requested pair as a single destination. Market data is cached and timestamped; auto-refresh is 60 seconds when enabled. Free data can be delayed. Synthetic data is explicitly labelled as demo data.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Run the test suite with `pytest -q`. Optional provider credentials belong in `.streamlit/secrets.toml` or the deployment secret manager; use `streamlit_config/secrets.toml.example` as a template. Never commit credentials. OpenRouter and NVIDIA access/model availability depend on current provider terms and account quota. Configure keys and currently available model identifiers before expecting remote AI responses.

## Architecture
`app.py` owns consolidated Streamlit navigation. `pages/` contains the home dashboard and combined destinations; the original page modules are reused without deleting their content. `utils/pricing.py` implements CRR, Boyle, Greeks, Asian pricing and hedging; `utils/explain.py` and `utils/assistant.py` provide interpretation, explainability and AI/rules modes. `api/providers.py` handles data source connectors and `api/market.py` caches market responses.

## Reference run
At S₀=K=100, r=5%, σ=20%, T=0.25 and N=100, the reference European call/put are 4.6050/3.3628, call delta is 0.5693, and European put–call parity residual is near zero. Real-market model output varies with the market inputs and is not a quote.

## Roadmap suggestions
1. Add automated CI for unit tests, formatting and Python syntax checks.
2. Add market-data freshness thresholds and provider health telemetry without exposing credentials.
3. Add caching and response-budget controls for AI providers, plus user-visible provider selection and status.
4. Add accessibility and responsive visual regression tests, then validate the Streamlit app in a deployed staging environment.
5. Add a reproducible model-validation notebook with documented data source, assumptions and limitations.

See `deployment.md` for deployment targets. Educational/research use only; not financial, investment, legal or professional advice.
