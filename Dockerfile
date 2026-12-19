# ---------- Stage 1: build the React app ----------
FROM node:24-slim AS frontend

WORKDIR /frontend

# Dependencies first, so that source changes keep them cached.
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build


# ---------- Stage 2: API that also serves the built app ----------
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.10 /uv /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:${PATH}"

WORKDIR /app

COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

COPY backend/alembic.ini ./
COPY backend/alembic/ ./alembic/
COPY backend/app/ ./app/
COPY --from=frontend /frontend/dist ./static/

# The database is in a volume, so it survives new versions of the image.
RUN useradd --create-home app && mkdir /data && chown app:app /data
USER app
ENV JANFINANCE_DB=/data/janfinance.db
VOLUME ["/data"]

EXPOSE 8010

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8010/health', timeout=4)"]

# Migrations run when the app starts.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010"]
