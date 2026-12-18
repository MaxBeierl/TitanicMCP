#!/usr/bin/env bash
# Starts the server from the runtime image (see build.sh) on port 8000.
# Extra arguments go to docker run, for example: -e OTEL_EXPORTER_OTLP_ENDPOINT=<url>
set -euo pipefail

docker run --rm -p 8000:8000 "$@" titanic-mcp
