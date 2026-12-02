# LatticeLab v1.1 → v1.2 audit

Scope: every file in the supplied zip (≈3,400 lines of Python, data, docs). Method: read all code; profile the engine; render each page headlessly; screenshot the running app.

## 1. Why the app felt slow
Measured: the pricing engine itself is **not** slow (European N=100 ≈ 0.14 ms, American ≈ 0.33 ms after tuning). The slowness was architectural.

| # | Cause | Effect | Fix |
|---|---|---|---|
| P1 | *Live Market Studio* executed four whole pages (16 `st.tabs`, each tab always runs) via `runpy` on every interaction, including Market Hub's network calls | every slider move re-ran ~everything; ≈6 s per rerun on a flaky network | one page per script; sections render **only the chosen one** |
| P2 | No memoisation of heavy analytics (Shapley, 15×15 price surface, 300-sample correlation, MC, hedging) | recomputed on every rerun | `utils/compute.py` (`st.cache_data`): input change 20–30 ms, section first compute 40–190 ms |
| P3 | `st.cache_data` cached *failures* and demo fallbacks for 5 min; one error cleared the whole cache | stale "demo" for 5 minutes; global `.clear()` | `utils/cache.py` TTL cache: ok 5 min, failure 20 s, per-key |
| P4 | 1.9 MB profile PNG and a 0.7 MB PDF base64-encoded into the page on every rerun | multi-MB websocket payloads | 15 KB JPEG, base64 computed once per process, PDF sent only when its section is open |
| P5 | Whole-page rerun for every Markets model input | selectors, fetch and charts redundant | Markets data/model block is an `st.fragment`; auto-refresh optional |
| P6 | American lattice used two `pow` per step; greeks priced the root again in hedging | small | one power table (≈2× faster American), `greeks()` returns the root price |
| P7 | Mini-tree drawn with 2 traces per edge (≈40 traces) | slow plot | single line trace |

## 2. Why the UI was confusing
- Two stacked "Model inputs" sidebars (different key prefixes) on the Studio page, a hero banner inside a hero banner, 16 tabs, and a full disclaimer card at the bottom of every page.
- KPI/"flex card" HTML on every view (5–8 per screen) with hover effects, none theme-aware.
- Navigation titles that did not match the page guide keys (the in-app "explain this page" returned nothing); Market Hub existed as a file but was only reachable through Studio.
- Fix: 8 destinations in 3 groups; **one** shared input bar; one plain page header; ≤1 metric row per section; native `st.metric`/containers; disclaimer as a one-line footer with a collapsible full text; Material icons; light/dark neutral CSS; responsive wrapping.

## 3. Bugs found
1. `Spot` input capped at 10 000 → `StreamlitValueAboveMaxError` when a market level such as Nifty (≈25 000) or Bovespa (≈130 000) was pushed in. 
2. Home "Run put simulation" stored `home_option_kind`, which nothing read → opened a call.
3. README/secrets/config advertised OpenRouter→NVIDIA fallback; `assistant.py` never called them.
4. `tests/test_providers.py` asserted a stale provider set (1 failing test at baseline).
5. `requirements.txt` lacked `matplotlib` (needed by `ppt/build_ppt.py`) and shipped `pytest`/`python-pptx` in production, plus unused `altair`.
6. Lattice with tiny σ / large r / few steps produced a probability outside [0, 1] and silently returned garbage; `T=0`, `N=0` or `N=10⁶` were unguarded. Now a clear `ValueError`, handled in the UI.
7. Narrative ("time value", "confidence") used the binomial price even when Trinomial was selected; "confidence" was an arbitrary score → replaced by *accuracy vs Black–Scholes* (relative error). Moneyness text was ambiguous (call/put both) → kind-specific.
8. `use_container_width` is deprecated/removed; `enableCORS=false` + XSRF triggers a Streamlit warning; devcontainer disabled XSRF.
9. Dead code (`var` computed twice in the geometric Asian, duplicate `demo_history`, duplicate `deployment.md`/`config.toml`, five legacy page files kept only for `runpy`).

## 4. Security / robustness
- HTML injection: user text (custom ticker) reached `unsafe_allow_html` KPI cards unescaped → everything escaped (`ui.esc`); ticker validated by regex before any request.
- CSV upload: unbounded `N`, no row validation → caps (500 rows, N ≤ 1000) and per-row errors; exports neutralise `= + - @` formulas.
- Contact form: raw SMTP exception text shown to visitors; header injection via name/subject; no rate limit → user-safe messages, CR/LF stripped, 30 s cool-down, mail-app fallback.
- Docker: non-root user, no test code in the image, pinned healthcheck interval.
- AI: provider errors are never surfaced (may contain keys); advice-seeking questions never reach a remote model; failing provider is skipped for 60 s.

## 5. Quant review (unchanged by design)
CRR/Boyle/American logic, Kemna–Vorst geometric control variate and exact Shapley match the original numbers. Notes for a future version: vega uses the notebook's +5-vol-point forward difference (bias grows with convexity; `greeks(vega_bump=0.01)` is available); realised vol uses 252 trading days for all assets; no dividend yield, so American calls equal European; rates default to USD T-bills. The original notebook issues (3.81 trinomial call, 35.09 Asian put, synthetic hedging table) remain documented in Learn → Documentation → Audit.

## 6. Verification
77 tests (was 34): engine edge cases, cache semantics, batch/CSV safety, provider chain (fallback, cool-down, no key leakage), market helpers, and headless render of every page plus key interactions. `ruff` clean.
