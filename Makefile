.PHONY: up down roles migrate load-olist catalog llm-smoke sql-check eval dev test lint

up:
	docker compose up -d --wait

down:
	docker compose down

roles:
	docker compose exec -T db psql -U postgres -d querymind -v ON_ERROR_STOP=1 -f - < backend/scripts/create_roles.sql

migrate:
	cd backend && .venv/bin/alembic upgrade head

load-olist:
	cd backend && .venv/bin/python -m scripts.load_olist

catalog:
	cd backend && .venv/bin/python -m scripts.build_catalog

llm-smoke:
	cd backend && .venv/bin/python -m scripts.llm_smoke

sql-check:
	cd backend && .venv/bin/python -m scripts.sql_check "$(SQL)"

eval:
	cd backend && .venv/bin/python -m app.eval.runner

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
