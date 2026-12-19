#!/usr/bin/env bash
# Builds the CI image, the runtime image, or both (default). Usage: build.sh [ci|runtime|all]
# The Docker layer cache makes a repeated build without changes cheap.
set -euo pipefail
cd "$(dirname "$0")/.."

target=${1:-all}
build() { docker build -q --target "$1" -t "$2" . >/dev/null; }

case $target in
  ci) build ci titanic-mcp-ci ;;
  runtime) build runtime titanic-mcp ;;
  all) build ci titanic-mcp-ci && build runtime titanic-mcp ;;
  *) echo "usage: $0 [ci|runtime|all]" >&2; exit 2 ;;
esac
