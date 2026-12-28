# Multi-stage hardened container for PantryPilot (Google ADK + FastAPI)
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.5.29 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY pantrypilot ./pantrypilot
COPY server.py a2a_server.py ./

RUN uv venv /app/.venv \
    && . /app/.venv/bin/activate \
    && uv pip install --no-cache ".[a2a]"


FROM python:3.12-slim AS runtime

RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid appgroup --create-home appuser

WORKDIR /app

COPY --from=builder --chown=appuser:appgroup /app/.venv /app/.venv
COPY --from=builder --chown=appuser:appgroup /app/pantrypilot /app/pantrypilot
COPY --from=builder --chown=appuser:appgroup /app/server.py /app/server.py
COPY --from=builder --chown=appuser:appgroup /app/a2a_server.py /app/a2a_server.py

RUN mkdir -p /app/data && chown -R appuser:appgroup /app/data

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8080 \
    PANTRYPILOT_DB_PATH=/app/data/pantrypilot.db \
    PANTRYPILOT_SESSION_BACKEND=sqlite \
    PANTRYPILOT_SESSION_DB_URL=sqlite:////app/data/sessions.db \
    PANTRYPILOT_ENABLE_WEB_UI=false \
    PANTRYPILOT_LOG_FORMAT=json

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=3)" || exit 1

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
