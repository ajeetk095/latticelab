.PHONY: install run test lint deck
install: ; pip install -r requirements-dev.txt
run:     ; streamlit run app.py
test:    ; python -m pytest
lint:    ; ruff check .
deck:    ; python ppt/build_ppt.py
