# Build from the repo root: docker build -f apps/api/Dockerfile .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
COPY packages/engine packages/engine
COPY packages/fooddb packages/fooddb
COPY apps/api apps/api
RUN uv sync --frozen --no-dev --package nutrition-api

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Render sets $PORT; default to 8000 locally.
CMD ["sh", "-c", "uvicorn nutrition_api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
