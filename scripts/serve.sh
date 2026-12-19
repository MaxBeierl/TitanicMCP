#!/usr/bin/env bash
# Builds the runtime image, then starts the server on port 8000.
# Extra arguments go to docker run, for example: -e OTEL_EXPORTER_OTLP_ENDPOINT=<url>
set -euo pipefail
cd "$(dirname "$0")/.."

scripts/build.sh runtime

docker run --rm -p 8000:8000 "$@" titanic-mcp
