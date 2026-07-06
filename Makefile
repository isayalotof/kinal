.PHONY: help install dev up down logs test clean build

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install Python dependencies
	pip install -r requirements.txt

dev: ## Install development dependencies
	pip install -r requirements-dev.txt

setup: ## Create .env file from example
	cp .env.example .env
	@echo "Created .env file. Please update with your configuration."

build: ## Build Docker images
	docker-compose build

up: ## Start all services
	docker-compose up -d
	@echo "Services started. API available at http://localhost:8000"
	@echo "API docs: http://localhost:8000/api/docs"

up-prod: ## Start all services with the production compose file
	docker compose -f docker-compose.prod.yml up -d --build

down-prod: ## Stop production services
	docker compose -f docker-compose.prod.yml down

down: ## Stop all services
	docker-compose down

restart: down up ## Restart all services

logs: ## Show logs from all services
	docker-compose logs -f

logs-api: ## Show logs from API service
	docker-compose logs -f api

logs-worker: ## Show logs from worker service
	docker-compose logs -f worker

logs-clickhouse: ## Show logs from ClickHouse
	docker-compose logs -f clickhouse

logs-redis: ## Show logs from Redis
	docker-compose logs -f redis

ps: ## Show running services
	docker-compose ps

shell-api: ## Open shell in API container
	docker-compose exec api bash

shell-clickhouse: ## Open ClickHouse client
	docker-compose exec clickhouse clickhouse-client

shell-redis: ## Open Redis CLI
	docker-compose exec redis redis-cli

test: ## Run tests
	pytest tests/ -v

test-cov: ## Run tests with coverage
	pytest tests/ -v --cov=app --cov-report=html --cov-report=term

format: ## Format code with black and ruff
	ruff check --fix app/ tests/
	black app/ tests/

lint: ## Lint code with ruff and black (as in CI)
	ruff check app/ tests/
	black --check app/ tests/

type-check: ## Type check with mypy
	mypy app/

clean: ## Clean up generated files
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf htmlcov/ .coverage .pytest_cache/

clean-docker: ## Remove all Docker containers and volumes
	docker-compose down -v
	docker system prune -f

health: ## Check health of all services
	@echo "Checking API health..."
	@curl -s http://localhost:8000/health | python -m json.tool || echo "API not responding"
	@echo "\nChecking detailed health..."
	@curl -s http://localhost:8000/health/detailed | python -m json.tool || echo "API not responding"

benchmark: ## Run simple benchmark
	@echo "Running benchmark..."
	@python scripts/benchmark.py

stats: ## Show event statistics
	@curl -s http://localhost:8000/api/events/stats | python -m json.tool

queue-stats: ## Show queue statistics
	@curl -s http://localhost:8000/api/events/queue/stats | python -m json.tool
