# One image: the built frontend served by the API process at /, the API under /api.
#   docker build -t kairo .
#   docker run -p 8000:8000 -e KAIRO_SECRET=$(openssl rand -hex 32) kairo

FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim AS app
COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src ./src
COPY data /app/data
RUN uv sync --frozen --no-dev
COPY --from=web /web/dist /app/frontend/dist

RUN useradd --system --uid 10001 kairo && mkdir -p /data && chown kairo /data
USER kairo

ENV PATH="/app/backend/.venv/bin:$PATH" \
    KAIRO_ENV=production \
    KAIRO_STATIC=/app/frontend/dist \
    KAIRO_DATA_DIR=/data
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8000/api/health').status != 200)"
CMD ["uvicorn", "kairo.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
