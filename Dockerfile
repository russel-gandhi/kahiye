# Single-service image for hosting (Render): the FastAPI API also serves the built website.
# Local development uses docker-compose.yml instead (separate nginx web container).

FROM node:24-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src ./src
RUN uv sync --frozen --no-dev
COPY --from=web /web/dist ./static

RUN useradd --create-home kahiye && chown -R kahiye /app
USER kahiye
ENV PATH="/app/.venv/bin:$PATH" STATIC_DIR=/app/static PORT=8000
EXPOSE 8000
# Render sets $PORT; shell form so it expands.
CMD uvicorn kahiye.api:app --host 0.0.0.0 --port ${PORT}
