#!/usr/bin/env bash
# Starts the runtime image and checks it over HTTP, as the platform and an agent would.
# Usage: e2e.sh [image]. Without an image, it builds the runtime image first.
set -euo pipefail
cd "$(dirname "$0")/.."

image=${1:-titanic-mcp}
port=${E2E_PORT:-8001}
[[ $# -eq 0 ]] && scripts/build.sh runtime

container=$(docker run -d --rm -p "$port:8000" "$image")
trap 'docker stop "$container" >/dev/null' EXIT
url=http://localhost:$port

fail() { echo "e2e failed: $1" >&2; docker logs "$container" >&2; exit 1; }

for _ in {1..30}; do curl -sf "$url/health" >/dev/null && break; sleep 1; done
curl -sf "$url/health" >/dev/null || fail "health check"

status=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$url/mcp")
[[ $status == 401 ]] || fail "request without token gave $status, not 401"

# Sends a JSON-RPC request to the MCP endpoint, as an agent does. The response is a server-sent
# event; its data line holds the JSON-RPC message.
mcp() {
  curl -sf "$url/mcp" \
    -H 'Authorization: Bearer e2e' \
    -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' \
    -d "{\"jsonrpc\": \"2.0\", \"id\": 1, $1}" \
    | sed -n 's/^data: //p'
}

# Agents discover the tool and its documentation through tools/list
tools=$(mcp '"method": "tools/list"') || fail "tool list"
# Only 4 levels deep, so that the schemas do not fill the log
jq '.result | delpaths([path(..) | select(length > 4)])' <<<"$tools"
jq -e --arg description "$(jq -r .description api/input_schema.json)" '
  .result.tools as $tools
  | ($tools | length) == 1
  and $tools[0].name == "query"
  and $tools[0].description == $description
  and ($tools[0].inputSchema | type) == "object"
  and ($tools[0].outputSchema | type) == "object"' <<<"$tools" >/dev/null \
  || fail "unexpected tool list"

response=$(mcp '"method": "tools/call",
  "params": {"name": "query", "arguments": {"metrics": ["passenger_count"]}}') || fail "tool call"
jq -e '.result.structuredContent == {"rows": [{"passenger_count": 891}]}' <<<"$response" >/dev/null \
  || fail "unexpected tool result: $response"

echo "e2e passed"
