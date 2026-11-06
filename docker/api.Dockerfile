FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium chromium-driver fonts-noto-cjk libgomp1 && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
COPY backend/src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --extra ml
COPY backend/tests ./tests
COPY backend/seeds ./seeds
COPY backend/alembic ./alembic
COPY backend/alembic.ini ./alembic.ini
ENV DATA_DIR=/app/data
EXPOSE 8000
CMD ["uv", "run", "--extra", "ml", "uvicorn", "jobda.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
