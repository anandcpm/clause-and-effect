# Clause & Effect — common commands. Run `make help`.
.PHONY: help install env seed reset backend frontend dev test build qa-env qa-up qa-down qa-logs qa-reset smoke docker-up docker-down

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-12s\033[0m %s\n",$$1,$$2}'

install: ## Install backend (uv) and frontend (npm) dependencies
	cd backend && uv sync
	cd frontend && npm install

env: ## Create .env from .env.example (if missing)
	@test -f .env && echo ".env already exists" || (cp .env.example .env && echo "Created .env — add OPENAI_API_KEY for generative answers")

seed: ## Load / refresh the synthetic demo dataset
	cd backend && uv run python -m scripts.seed

reset: ## Wipe documents, vectors, chats and metrics, then re-seed
	cd backend && uv run python -m scripts.seed --reset

backend: ## Run the FastAPI backend on :8000 (auto-reload)
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend: ## Run the Vite dev server on :5173
	cd frontend && npm run dev

dev: ## Run backend and frontend together
	./scripts/dev.sh

test: ## Run backend tests (offline) and frontend type-check
	cd backend && uv run pytest
	cd frontend && npm run typecheck

build: ## Production build of the frontend
	cd frontend && npm run build

qa-env: ## Create .env.qa from .env.qa.example (if missing)
	@test -f .env.qa && echo ".env.qa already exists" || (cp .env.qa.example .env.qa && chmod 600 .env.qa && echo "Created .env.qa — set ACCESS_PASSWORD (and a QA OPENAI_API_KEY for real answers)")

qa-up: ## Build the PROD image and run it as local QA (http://localhost:8080)
	@test -f .env.qa || (echo "No .env.qa — run 'make qa-env' first" && exit 1)
	docker compose up --build -d
	@echo "QA starting at http://localhost:8080  (logs: make qa-logs)"

qa-down: ## Stop local QA (keeps its data)
	docker compose down

qa-logs: ## Follow local QA logs
	docker compose logs -f app

qa-reset: ## Stop local QA and delete its data (re-seeds on next qa-up)
	docker compose down -v

smoke: ## Smoke-test QA, or PROD with URL=https://… (signs in; 4 model calls)
	python3 scripts/smoke.py $(or $(URL),http://localhost:8080) $(ARGS)

docker-up: qa-up
docker-down: qa-down
