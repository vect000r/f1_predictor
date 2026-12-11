FROM node:26.12-slim AS web-build
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build
RUN test -z "$(find dist -name '*.map')"

FROM python:3.13-slim AS server-build
COPY --from=ghcr.io/astral-sh/uv:0.12.17 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY server/pyproject.toml server/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY server/ ./
RUN uv sync --locked --no-dev

FROM python:3.13-slim AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
RUN groupadd --gid 1000 app && useradd --uid 1000 --gid 1000 --no-create-home app
COPY --from=server-build /app /app
COPY --from=web-build /web/dist /app/static
COPY --chmod=0755 docker/entrypoint.sh /app/docker/entrypoint.sh
ENV PATH=/app/.venv/bin:$PATH STATIC_DIR=/app/static PYTHONUNBUFFERED=1 DATABASE_URL=sqlite:////data/app.db MODEL_DIR=/data/models
WORKDIR /app
EXPOSE 8080
ENTRYPOINT ["/app/docker/entrypoint.sh"]
