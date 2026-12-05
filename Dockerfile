# syntax=docker/dockerfile:1

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --extra postgres --no-install-project

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app

RUN groupadd --system adk && useradd --system --gid adk --create-home adk

COPY --from=builder --chown=adk:adk /app/.venv /app/.venv
COPY --chown=adk:adk main.py ./
COPY --chown=adk:adk swarm ./swarm
COPY --chown=adk:adk dashboard ./dashboard

RUN mkdir -p /app/.adk/artifacts && chown -R adk:adk /app/.adk /app/swarm/config

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    SERVE_WEB_INTERFACE=true

USER adk
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/list-apps', timeout=3)"

CMD ["sh", "-c", "exec uvicorn main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8000}"]
