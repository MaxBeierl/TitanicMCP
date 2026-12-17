#!/usr/bin/env bash
# This script was written by Claude Code.
# Stop hook: run the test suite when Claude finishes; if it fails, exit 2 so
# Claude keeps working and fixes it. Skips silently if there are no tests.
set -u

input=$(cat)

# Avoid an infinite loop: if we already forced a continuation, let Claude stop.
if [ "$(jq -r '.stop_hook_active // false' <<<"$input")" = "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

out=$(uv run pytest -q -x --no-header 2>&1)
status=$?

case $status in
0 | 5) exit 0 ;; # passed, or no tests collected
*)
  {
    echo "Tests failed. Fix them before finishing:"
    echo
    tail -n 40 <<<"$out"
  } >&2
  exit 2
  ;;
esac
