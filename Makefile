.PHONY: help up down build logs ps psql-target psql-coach migrate seed test lint fmt clean

help:
	@echo "pgcoach — Postgres query-health advisor"
	@echo ""
	@echo "  make up        Build images and start the full stack"
	@echo "  make down      Stop everything"
	@echo "  make build     Rebuild images"
	@echo "  make logs      Tail logs from all services"
	@echo "  make ps        Show running services"
	@echo "  make migrate   Run Alembic migrations on coach-db"
	@echo "  make seed      Re-seed target-db (destructive)"
	@echo "  make psql-target   Open psql against target-db"
	@echo "  make psql-coach    Open psql against coach-db"
	@echo "  make test      Run the pytest suite"
	@echo "  make lint      Run ruff"
	@echo "  make fmt       Format with ruff"
	@echo "  make clean     Remove containers and volumes"

up:
	docker compose --env-file .env up --build -d
	@echo ""
	@echo "Dashboard:  http://localhost:3000"
	@echo "API docs:   http://localhost:8000/docs"

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f --tail=100

ps:
	docker compose ps

migrate:
	docker compose run --rm api alembic upgrade head

seed:
	docker compose exec target-db psql -U postgres -d acme -f /docker-entrypoint-initdb.d/02_seed.sql

psql-target:
	docker compose exec target-db psql -U postgres -d acme

psql-coach:
	docker compose exec coach-db psql -U pgcoach -d pgcoach

test:
	docker compose run --rm api pytest -v

lint:
	ruff check pgcoach tests

fmt:
	ruff format pgcoach tests
	ruff check --fix pgcoach tests

clean:
	docker compose down -v
