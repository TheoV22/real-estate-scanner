.PHONY: run test lint format typecheck dev-backend dev-frontend

VENV_BIN := .venv/bin

run:
	PYTHONPATH=backend/src:backend $(VENV_BIN)/python scripts/main.py

dev-backend:
	PYTHONPATH=backend/src:backend $(VENV_BIN)/uvicorn backend.src.adapters.api.main:app --reload --port 8000

test:
	PYTHONPATH=backend/src:backend $(VENV_BIN)/pytest backend/tests -v

test-cov:
	PYTHONPATH=backend/src:backend $(VENV_BIN)/pytest --cov=backend/src --cov-report=term-missing backend/tests

lint:
	$(VENV_BIN)/ruff check .

format:
	$(VENV_BIN)/ruff format .

typecheck:
	$(VENV_BIN)/mypy backend/src