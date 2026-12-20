FROM ghcr.io/astral-sh/uv:python3.15-trixie-slim AS base

WORKDIR /app
# The venv lives outside /app, so CI can mount the checkout over /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_DEV=1 UV_PROJECT_ENVIRONMENT=/opt/venv

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project # keep in there to improve caching, even though it is redundant with the next uv sync
COPY api ./api
COPY data ./data
COPY src ./src
RUN uv sync --locked

# CI image: adds the dev tools. CI mounts the checkout and runs all checks in this image.
FROM base AS ci
ENV UV_NO_DEV=0
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
# Mounted checkouts belong to another user; without this git refuses to work in them
RUN git config --system --add safe.directory '*'
RUN uv sync --locked
COPY tests ./tests

# Last stage = default target: the image we ship
FROM base AS runtime

# Tracing export is configured here, not in code (ADR 0008). To enable it, set
# OTEL_TRACES_EXPORTER=otlp and OTEL_EXPORTER_OTLP_ENDPOINT at deploy time
# UV_NO_CACHE: the user `nobody` has no home directory for the uv cache
ENV UV_NO_CACHE=1 \
    FASTMCP_HOST=0.0.0.0 \
    FASTMCP_PORT=8000 \
    TITANIC_MCP_DATABASE=/app/data/titanic.db \
    OTEL_SERVICE_NAME=titanic-mcp \
    OTEL_TRACES_EXPORTER=none \
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

USER nobody
EXPOSE $FASTMCP_PORT
CMD ["uv", "run", "--no-sync", "python", "-m", "titanic_mcp"]
