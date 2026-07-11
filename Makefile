.PHONY: dev dev-frontend dev-backend prod clean install-frontend build-frontend install-backend test-backend build-benchmarks check-benchmarks help

.DEFAULT_GOAL := help

dev: ## Start the Docker development stack
	docker compose up

dev-frontend: ## Start only the frontend container
	docker compose up frontend

dev-backend: ## Start only the backend container
	docker compose up backend

prod: ## Start the local production Docker stack
	docker compose -f docker-compose.prod.yml up -d

clean: ## Stop local containers and remove their volumes
	docker compose down -v
	docker compose -f docker-compose.prod.yml down -v

install-frontend: ## Install frontend dependencies
	cd frontend && npm install

build-frontend: ## Build the production frontend
	cd frontend && npm run build

install-backend: ## Install backend dependencies
	cd backend && pip install -r requirements.txt

test-backend: ## Run backend tests
	cd backend && python -m unittest discover -s app/tests -v

build-benchmarks: ## Regenerate the compact benchmark artifact from raw sources
	cd backend && python scripts/generate_benchmarks.py

check-benchmarks: ## Check the artifact against locally available raw sources
	cd backend && python scripts/generate_benchmarks.py --check

help: ## Show available commands
	@echo "Usage: make [target]"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort
