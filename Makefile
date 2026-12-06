# Clause & Effect — common commands. Run `make help`.
.PHONY: help install env seed reset backend frontend dev test build docker-up docker-down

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

docker-up: ## Build and start with Docker Compose (http://localhost:8080)
	docker compose up --build

docker-down:
	docker compose down
