.PHONY: help build up down logs test clean restart ps

help:
	@echo "PKI-Based 2FA Microservice - Available Commands"
	@echo ""
	@echo "  make build    - Build Docker image"
	@echo "  make up       - Start services"
	@echo "  make down     - Stop services"
	@echo "  make restart  - Restart services"
	@echo "  make logs     - View service logs"
	@echo "  make test     - Run API tests"
	@echo "  make ps       - Show running containers"
	@echo "  make clean    - Remove containers and images"
	@echo "  make help     - Show this help message"

build:
	docker-compose build

up:
	docker-compose up -d
	@echo "Waiting for API to be ready..."
	@sleep 3
	@curl -s http://localhost:8080/health || echo "API may still be starting..."

down:
	docker-compose down

restart: down up

logs:
	docker-compose logs -f app

test: up
	@echo "Running API tests..."
	python test_api.py

ps:
	docker-compose ps

clean:
	docker-compose down -v
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name ".DS_Store" -delete

shell:
	docker-compose exec app /bin/bash

cron-logs:
	docker-compose exec app cat /data/cron.log

health:
	curl -s http://localhost:8080/health | python -m json.tool

data-ls:
	docker-compose exec app ls -la /data/

.DEFAULT_GOAL := help
