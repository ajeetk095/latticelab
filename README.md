# LatticeLab

**See the market. Price the possibility. Understand every risk.**

LatticeLab is an interactive, explainable derivative-pricing app built from the MScFE 620 Derivative Pricing Group Work Project #1 (Group 9450). It prices European and American options with binomial and trinomial lattices, explains the risk behind each number, and connects the model to live (or clearly labelled demo) market data. The engine is a numerical pricing model, not a trained ML model, and nothing here is investment advice.

![Overview](docs/screenshots/overview.png)

## What's in the app (8 pages, one input bar)
| Page | What it does |
|---|---|
| **Overview** | Latest market observation, 3-month ATM call/put, volatility, one chart; open either option in *Price* |
| **Markets** | Segment → Country → Market/Firm (100-entry registry) or any ticker; data, volatility + rate, pricing model, option-chain check, plain-English guide |
| **Price** | One shared scenario → price, Greeks, value-vs-spot chart; compare up to 4 scenarios; batch-price a CSV |
| **Analyze** | Convergence, strikes & put–call parity, delta hedging, Asian options, Shapley explainability, model-quality checks |
| **Ask** | Chat about the model and your scenario (OpenRouter → NVIDIA NIM → legacy LLM, with an offline fallback) |
| **Learn** | Beginner tour with an interactive tree, plus install, structure, model, data, audit, deployment docs |
| **Research** | Original report, conclusions, 15-slide presentation, downloads |
| **About & Contact** | Developer profile and contact form |

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Developers: `pip install -r requirements-dev.txt`, then `make test`, `make lint`, `make deck`.
Optional provider keys go in `.streamlit/secrets.toml` (template: `.streamlit/secrets.toml.example`) or environment variables – never commit them. Remote AI availability depends on each provider's terms, quota and the model id you configure.

## Architecture
`app.py` is the shell (config, theme, grouped navigation, sidebar assistant, footer). Each page is a script in `views/`; Streamlit runs only the selected one. `utils/pricing.py` is the pure NumPy/SciPy engine (validated inputs); `utils/compute.py` memoises analytics with `st.cache_data`; `utils/state.py` holds the single shared scenario; `api/market.py` + `api/providers.py` fetch data through a TTL cache that never keeps failures for long. Details: `docs/ARCHITECTURE.md`. What changed and why: `docs/AUDIT.md` and `CHANGELOG.md`.

## Reference run
At S₀=K=100, r=5 %, σ=20 %, T=0.25, N=100: European call/put **4.6050 / 3.3628**, call delta **0.5693**, put–call parity residual ≈ 0. Locked by the test-suite (`pytest`, 77 tests).

## Roadmap
1. Provider health telemetry and data-freshness thresholds. 2. Visual-regression tests on a staging deploy. 3. Reproducible model-validation notebook. 4. Dividend yield and stochastic-volatility models.

Deployment targets: `documentation/deployment.md`. Educational/research use only; not financial, investment, legal or professional advice.
