.PHONY: help build up up-openai down logs logs-all health test clean shell db-shell seed migrate rebuild

-include .env
export

COMPOSE := docker compose
PUBLIC_PROTOCOL ?= http
PUBLIC_HOST ?= 127.0.0.1
API_PORT ?= 8010
UI_PORT ?= 4000
OLLAMA_PORT ?= 11434
API_URL := $(PUBLIC_PROTOCOL)://$(PUBLIC_HOST):$(API_PORT)
UI_URL := $(PUBLIC_PROTOCOL)://$(PUBLIC_HOST):$(UI_PORT)
OLLAMA_URL := $(PUBLIC_PROTOCOL)://$(PUBLIC_HOST):$(OLLAMA_PORT)

help:
	@echo "FreightGuard commands"
	@echo ""
	@echo "  make up           Start the stack using the host/IP configured in .env"
	@echo "  make up-openai    Start the stack with OpenAI instead of Ollama"
	@echo "  make down         Stop the stack"
	@echo "  make build        Build images"
	@echo "  make rebuild      Rebuild images and restart the stack"
	@echo "  make logs         Follow app logs"
	@echo "  make logs-all     Follow all service logs"
	@echo "  make health       Check API, database, UI, and Ollama health"
	@echo "  make test         Run backend tests in the app container"
	@echo "  make seed         Rerun database seeding"
	@echo "  make migrate      Run database migrations"
	@echo "  make shell        Open a shell in the app container"
	@echo "  make db-shell     Open a PostgreSQL shell"
	@echo "  make clean        Remove containers, volumes, and local cache files"
	@echo ""

build:
	$(COMPOSE) build

up:
	$(COMPOSE) up --build -d
	@echo "Waiting for services..."
	@sleep 8
	@echo "Public host: $(PUBLIC_HOST)"
	@echo "API: $(API_URL)"
	@echo "Docs: $(API_URL)/docs"
	@echo "UI: $(UI_URL)"
	@echo "Add Bills: $(UI_URL)/add-bills"

up-openai:
	LLM_PROVIDER=openai $(COMPOSE) up --build -d postgres app ui
	@echo "Waiting for services..."
	@sleep 8
	@echo "Public host: $(PUBLIC_HOST)"
	@echo "API: $(API_URL)"
	@echo "Docs: $(API_URL)/docs"
	@echo "UI: $(UI_URL)"
	@echo "Add Bills: $(UI_URL)/add-bills"

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f app

logs-all:
	$(COMPOSE) logs -f

health:
	@echo "API"
	@curl -fsS $(API_URL)/health || (echo "API check failed" && exit 1)
	@echo ""
	@echo "UI"
	@curl -fsS $(UI_URL) > /dev/null || (echo "UI check failed" && exit 1)
	@echo "ok"
	@echo "Database"
	@$(COMPOSE) exec postgres pg_isready -U freightguard
	@if $(COMPOSE) ps --services --filter status=running | grep -qx 'ollama'; then \
		echo "Ollama"; \
		curl -fsS $(OLLAMA_URL)/api/tags > /dev/null || (echo "Ollama check failed" && exit 1); \
		echo "ok"; \
	else \
		echo "Ollama"; \
		echo "skipped"; \
	fi

test:
	$(COMPOSE) exec app pytest tests/ -v

seed:
	$(COMPOSE) exec app python scripts/seed_database.py

migrate:
	$(COMPOSE) exec app alembic upgrade head

shell:
	$(COMPOSE) exec app /bin/sh

db-shell:
	$(COMPOSE) exec postgres psql -U freightguard -d freightguard

clean:
	$(COMPOSE) down -v --remove-orphans
	rm -rf .pytest_cache htmlcov
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

rebuild:
	$(COMPOSE) down
	$(COMPOSE) up --build -d
	@echo "Public host: $(PUBLIC_HOST)"
	@echo "API: $(API_URL)"
	@echo "UI: $(UI_URL)"
