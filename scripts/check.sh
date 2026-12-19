#!/usr/bin/env bash
# Builds the CI image, then runs pre-commit and the tests on the working tree inside it.
set -euo pipefail
cd "$(dirname "$0")/.."

scripts/build.sh ci

run() { docker run --rm -v "$PWD:/work" -w /work titanic-mcp-ci uv run "$@"; }

run pre-commit run --all-files --show-diff-on-failure
run pytest "$@"
