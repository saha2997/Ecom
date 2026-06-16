.PHONY: setup lint format test docker-up docker-down

VENV = .venv
PYTHON = $(VENV)/bin/python
PIP = $(VENV)/bin/pip

setup:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install black ruff pytest pytest-asyncio httpx fastapi uvicorn sqlalchemy psycopg2-binary passlib bcrypt pyjwt pydantic pydantic-settings redis opensearch-py qdrant-client aiokafka cryptography aiosqlite asyncpg greenlet
	$(PIP) install -e libs/shared-core

lint:
	$(VENV)/bin/black --check .
	$(VENV)/bin/ruff check .

format:
	$(VENV)/bin/black .
	$(VENV)/bin/ruff check --fix .

test:
	PYTHONPATH=libs/shared-core:services/user-service $(VENV)/bin/pytest services/user-service/tests
	PYTHONPATH=libs/shared-core:services/product-service $(VENV)/bin/pytest services/product-service/tests
	PYTHONPATH=libs/shared-core:services/api-gateway $(VENV)/bin/pytest services/api-gateway/tests

docker-up:
	docker compose up -d

docker-down:
	docker compose down
