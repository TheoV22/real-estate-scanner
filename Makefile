.PHONY: run enrich test test-cov lint format typecheck dev-backend dev-frontend app

VENV_BIN := .venv/bin

app:
	@make -j 2 dev-backend dev-frontend

run:
	PYTHONPATH=backend/src:backend $(VENV_BIN)/python scripts/main.py

enrich:
	PYTHONPATH=.:backend/src $(VENV_BIN)/python scripts/enrich.py

dev-frontend:
	cd frontend	&& npm run dev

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