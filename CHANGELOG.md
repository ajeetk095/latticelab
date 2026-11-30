# Changelog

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
| `streamlit_config/secrets.toml.example` | `[smtp]` kept; added `[alpaca] [polygon] [twelvedata] [fred] [llm]` |
| `README.md`, `deployment.md`, `documentation/deployment.md` | v1.1 notes / checklist |

### Where YOU must update
1. Create `.streamlit/secrets.toml` from `streamlit_config/secrets.toml.example` and fill only the providers you have.
2. Replace the LinkedIn/GitHub placeholders in `utils/ui.py` (`DEV`) — pre-existing TODO.
3. Verify the Yahoo symbols in `data/markets_registry.csv` for your markets (they could not be test-fetched offline).
