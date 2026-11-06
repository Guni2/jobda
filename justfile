up:
    docker compose up -d

migrate:
    cd backend && uv run alembic upgrade head

test:
    cd backend && uv run pytest -m "not live"
    cd web && npm test

lint:
    cd backend && uv run ruff check . && uv run mypy src
    cd web && npm run lint

web:
    cd web && npm run dev

crawl site:
    cd backend && uv run jobda crawl --site {{site}}

run-all:
    cd backend && uv run jobda run-all --site all
