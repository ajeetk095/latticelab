# Changelog

## v1.2.0 — UX redesign, performance, hardening
All research content, the pricing logic and every feature of v1.0/v1.1 are preserved (reference values 4.605026 / 3.362806 are unchanged). Full reasoning: `docs/AUDIT.md`.

### Where things moved
| v1.1 | v1.2 |
|---|---|
| `1_Home.py` | `views/overview.py` (three marketing cards → one collapsible; "Run put" button now really opens a put) |
| `2_Live_Market_Studio.py` (ran 4 pages at once) + `2_Live_Simulation.py` | `views/price.py` (Price & Greeks · Compare scenarios · Batch CSV) |
| `13_Market_Hub.py` + `4_Real_Time_Data.py` | `views/markets.py` (free-ticker = *Custom ticker* segment; 60 s auto-refresh kept) |
| `3_Explainability.py` + `11_Analytics.py` | `views/analyze.py` (6 lazily-computed sections) |
| `12_Ask_the_Model.py` | `views/ask.py` |
| `5_Learn.py` + `6_Model_Guide.py` + `10_Documentation.py` | `views/learn.py` |
| `5_Research_Library.py` + `6_Research_Report.py` + `7_Presentation.py` | `views/research.py` |
| `7_About_Contact.py` + `8_About_Developer.py` + `9_Contact.py` | `views/about.py` |
| `utils/layout.py`, `ui.param_sidebar` | `assets/theme.css`, `utils/state.py` (one shared input bar) |
| `streamlit_config/*`, root `deployment.md` | `.streamlit/secrets.toml.example`, `documentation/deployment.md` (duplicates removed) |

### New
`utils/state.py`, `utils/compute.py`, `utils/charts.py`, `utils/cache.py`, `utils/batch.py`, `assets/theme.css`, `assets/logo.svg`, `assets/ajeet_img_400.jpg`,
`conftest.py`, `pyproject.toml`, `requirements-dev.txt`, `Makefile`, `.github/workflows/ci.yml`, `docs/`, 43 new tests (77 total).

### Fixed
- Index levels above 10 000 (Nifty, Bovespa…) crashed the spot input; "Run put" opened a call; failed fetches were cached for 5 minutes; stale `test_providers`; README/secrets promised OpenRouter→NVIDIA fallback that the code never implemented (now real, with cool-down); `matplotlib` missing from requirements; deprecated `use_container_width`; CORS/XSRF config conflict; Docker image ran as root; unescaped HTML in KPI cards; CSV-formula injection on export; unbounded `N` in CSV upload; raw SMTP errors shown to visitors; inconsistent narrative when the trinomial lattice was selected.

## v1.1.0 — Market Hub, multi-provider data, AI assistant, design layer
All v1.0 features, pages, research materials and the pricing engine are unchanged (original 10 tests still pass).

### New files
| File | Purpose |
|---|---|
| `pages/13_Market_Hub.py` | Segment → Country → Market/Firm dropdowns, data source, Fetch fresh / Reset, live data, model simulation, option-chain check, plain-English tab |
| `data/markets_registry.csv` | The 30 exchanges + 70 brokerage firms (country, products, benchmark ticker, connector). **Edit this to add/re-map entries** |
| `api/providers.py` | Connectors: Yahoo, Alpaca, Polygon, Twelve Data, FRED, Yahoo option chains; scrubbed errors; Demo fallback |
| `utils/config.py` | Safe secrets/env reader (keys never displayed) |
| `utils/registry.py` | Registry loader/filters |
| `utils/assistant.py` | AI assistant (LLM mode with `[llm]` key, offline guide mode otherwise) |
| `tests/test_registry.py`, `test_providers.py`, `test_assistant.py` | 24 new tests |

### Modified files (additive)
| File | Change |
|---|---|
| `app.py` | Registers Market Hub; mounts sidebar AI assistant on every page; version caption → v1.1.0 |
| `utils/ui.py` | New design layer `CSS_V2` + helpers (`badge`, `banner`, `section`, `entity_card`); `param_sidebar` publishes inputs to the assistant |
| `api/market.py` | Appended cached wrappers (`get_market_data`, `get_risk_free_any`, `get_option_chain`); old functions untouched |
| `pages/1_Home.py` | Extra "Market Hub" button |
| `pages/12_Ask_the_Model.py` | Uses new assistant engine (same UI/buttons) |
| `pages/10_Documentation.py` | New "Market Hub & AI (v1.1)" tab |
| `pages/9_Contact.py` | SMTP-missing warning no longer lists secret section names to visitors |
| `requirements.txt` | `requests>=2.31` |
| `.streamlit/secrets.toml.example` | `[smtp]` kept; added `[alpaca] [polygon] [twelvedata] [fred] [llm]` |
| `README.md`, `deployment.md`, `documentation/deployment.md` | v1.1 notes / checklist |

### Where YOU must update
1. Create `.streamlit/secrets.toml` from `.streamlit/secrets.toml.example` and fill only the providers you have.
2. Replace the LinkedIn/GitHub placeholders in `utils/ui.py` (`DEV`) — pre-existing TODO.
3. Verify the Yahoo symbols in `data/markets_registry.csv` for your markets (they could not be test-fetched offline).
