.PHONY: help setup test lint docker-config db-migrate cdc-up cdc-topics cdc-register cdc-test lakehouse-up lakehouse-buckets lakehouse-test up down

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "} {printf "%-16s %s\n", $$1, $$2}'

setup: ## Create venv and install development dependencies
	python3.11 -m venv .venv
	. .venv/bin/activate && python -m pip install --upgrade pip
	. .venv/bin/activate && python -m pip install -r requirements-dev.txt
	@test -f .env || cp .env.example .env

test: ## Run the test suite
	. .venv/bin/activate && python -m pytest

lint: ## Check Python style
	. .venv/bin/activate && ruff check .

docker-config: ## Validate Compose configuration using local example values
	docker compose --env-file .env.example config --quiet

db-migrate: ## Apply pending SQL migrations to the running PostgreSQL service
	./scripts/db-migrate.sh

cdc-up: ## Start PostgreSQL, Kafka, apply migrations, then start Kafka Connect
	docker compose up -d postgres kafka
	./scripts/db-migrate.sh
	docker compose up -d connect
	./scripts/kafka/create-cdc-topics.sh

cdc-topics: ## Create the local CDC topics
	./scripts/kafka/create-cdc-topics.sh

cdc-register: ## Register or update the Debezium PostgreSQL connector
	python scripts/kafka/register_connector.py

cdc-test: ## Run the opt-in end-to-end CDC test with temporary synthetic records
	RUN_CDC_E2E=1 python -m pytest -m cdc

lakehouse-up: ## Start MinIO AIStor locally without changing existing services
	docker compose up -d --wait minio

lakehouse-buckets: ## Create Bronze/Silver/Gold/Checkpoint buckets idempotently
	./scripts/lakehouse/init-buckets.sh

lakehouse-test: ## Test MinIO S3 operations and Delta/S3A across a Spark container restart
	./scripts/lakehouse/test-storage.sh

up: ## Start the local infrastructure (explicit action)
	docker compose up -d

down: ## Stop local containers without deleting persisted volumes
	docker compose down
