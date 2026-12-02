# Architecture (v1.2)

```
app.py ── st.navigation ── views/*.py (one script per page, only the selected one runs)
              │
              ├─ utils/state.py     shared scenario (st.session_state["scn"]) + the single input bar
              ├─ utils/compute.py   st.cache_data wrappers  ──►  utils/pricing.py, utils/explain.py  (pure, no Streamlit)
              ├─ utils/batch.py     CSV batch pricing (pure pandas)
              ├─ utils/assistant.py provider chain OpenRouter → NVIDIA → [llm] → offline rules
              └─ api/market.py ──► utils/cache.py (TTL, failure-aware) ──► api/providers.py (Yahoo/Alpaca/Polygon/TwelveData/FRED)
```

Design rules
1. **Pure core, thin UI.** Anything numerical lives in a module that does not import Streamlit, so it is unit-tested directly.
2. **Compute once.** Heavy or repeated analytics are memoised by their (hashable) inputs; moving one input re-prices only what changed.
3. **Render only what is visible.** Sections use a single-choice control instead of `st.tabs` (which runs every tab). The Markets data/model block is an `st.fragment`, so editing a model input does not re-run the selectors.
4. **One scenario.** Price, Analyze and Ask share one input bar; programmatic changes bump a version so widgets are rebuilt from clamped values.
5. **Never cache a failure for long.** Successful fetches live 5 minutes, failures/demo fallbacks 20 seconds.
6. **Native components first.** `st.metric`, `st.container(border=True)`, `st.dataframe`; custom HTML only for chips/banners, always escaped. One stylesheet (`assets/theme.css`), theme-neutral for light/dark.
