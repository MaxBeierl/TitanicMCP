#!/usr/bin/env bash
# Runs pre-commit and the tests on the working tree, inside the CI image (see build.sh).
set -euo pipefail
cd "$(dirname "$0")/.."

run() { docker run --rm -v "$PWD:/work" -w /work titanic-mcp-ci uv run "$@"; }

run pre-commit run --all-files --show-diff-on-failure
run pytest "$@"
