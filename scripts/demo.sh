#!/usr/bin/env bash
# Starts the server with Jaeger and sends a tool call for each valid test input, so that traces are visible at once.
# Server: http://localhost:8000/mcp, Jaeger UI: http://localhost:16686. Ctrl+C stops both.
# Extra arguments go to docker compose up, for example: --force-recreate
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose up --build --detach "$@"
trap 'docker compose down' EXIT

for _ in {1..30}; do curl -sf http://localhost:8000/health >/dev/null && break; sleep 1; done

call() {
  curl -s http://localhost:8000/mcp \
    -H 'Authorization: Bearer demo' \
    -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' \
    -d "{\"jsonrpc\": \"2.0\", \"id\": 1, \"method\": \"tools/call\",
         \"params\": {\"name\": \"query\", \"arguments\": $1}}" >/dev/null
}

count=0
for input in tests/data/input_schema/valid/*.json; do
  call "$(jq -c . "$input")"
  count=$((count + 1))
done
# Invalid input, to show a failed call in the traces
call '{"metrics": ["unknown"]}'
count=$((count + 1))

echo "Sent $count tool calls. Open the Jaeger UI at http://localhost:16686, service titanic-mcp."
docker compose logs --follow titanic-mcp
