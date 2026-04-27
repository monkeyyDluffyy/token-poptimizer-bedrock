PYTHON ?= python
VENV ?= .venv

.PHONY: venv install test run

venv:
	$(PYTHON) -m venv $(VENV)

install:
	. $(VENV)/bin/activate && pip install -r requirements.txt

test:
	. $(VENV)/bin/activate && pytest -q

run:
	. $(VENV)/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
