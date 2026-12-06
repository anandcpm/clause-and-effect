# Clause & Effect as ONE container: FastAPI serves the API and the built React app.
# Used by Render (render.yaml) and `make docker-up`; runs the same on Fly, Cloud Run or ECS.

# --- 1. Build the frontend -----------------------------------------------------------
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- 2. Python runtime ---------------------------------------------------------------
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
WORKDIR /app/backend
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY data/seed /app/data/seed
COPY --from=web /web/dist /app/frontend/dist

# State (SQLite, Chroma, uploads) lives on a mounted disk at /data; the app seeds it on
# first start. Secrets come from the host's environment, never from the image.
ENV DATA_DIR=/data SEED_DIR=/app/data/seed FRONTEND_DIST=/app/frontend/dist \
    PATH="/app/backend/.venv/bin:$PATH"
EXPOSE 8000
# One worker: the rate limiter and answer cache live in memory. --proxy-headers so rate
# limits see the visitor's IP and cookies are marked Secure behind the host's HTTPS proxy.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
