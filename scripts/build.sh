#!/usr/bin/env bash
# Builds the CI image and the runtime image from the Dockerfile.
set -euo pipefail
cd "$(dirname "$0")/.."

docker build --target ci -t titanic-mcp-ci .
docker build --target runtime -t titanic-mcp .
