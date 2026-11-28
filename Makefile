.PHONY: up down migrate dev test lint

up:
	docker compose up -d --wait

down:
	docker compose down

migrate:
	cd backend && .venv/bin/alembic upgrade head

dev:
	@trap 'kill 0' EXIT; \
	(cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

test:
	cd backend && .venv/bin/pytest
	cd frontend && npm run lint && npx tsc --noEmit

lint:
	cd backend && .venv/bin/ruff check . && .venv/bin/mypy app
	cd frontend && npm run lint && npx tsc --noEmit
