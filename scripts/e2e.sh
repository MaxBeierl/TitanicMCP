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
# Only 5 levels deep, so that the schemas do not fill the log
jq '.result | delpaths([path(..) | select(length > 5)])' <<<"$tools"
jq -e --arg description "$(jq -r .description api/input_schema.json)" '
  .result.tools as $tools
  | ($tools | length) == 1
  and $tools[0].name == "query"
  and $tools[0].description == $description
  and ($tools[0].inputSchema | type) == "object"
  and ($tools[0].outputSchema | type) == "object"' <<<"$tools" >/dev/null \
  || fail "unexpected tool list"

# Every valid input of the schema tests must give the expected output of the same name. New files in
# the directory apply at once.
for input in tests/data/input_schema/valid/*.json; do
  expected=tests/data/expected_output/$(basename "$input")
  [[ -f $expected ]] || fail "no expected output for $input"
  response=$(mcp '"method": "tools/call",
    "params": {"name": "query", "arguments": '"$(jq -c . "$input")"'}') || fail "tool call $input"
  # No row order is guaranteed, so rows are sorted by their values that are not numbers. The expected
  # numbers have 6 decimals; rounding both sides would fail at a boundary like .5
  jq -e --slurpfile expected "$expected" '
    def sorted: .rows | sort_by(with_entries(select(.value | type != "number")));
    def same($e): . as $r | keys == ($e | keys)
      and all(keys[]; . as $k | if ([$r[$k], $e[$k]] | map(type) | unique) == ["number"]
        then (($r[$k] - $e[$k]) | fabs) < 1e-6 else $r[$k] == $e[$k] end);
    (.result.structuredContent | sorted) as $rows | ($expected[0] | sorted) as $expected
    | .result.isError != true and ($rows | length) == ($expected | length)
      and all(range($rows | length); . as $i | $rows[$i] | same($expected[$i]))' \
    <<<"$response" >/dev/null || fail "unexpected tool result for $input: $response"
done

echo "e2e passed"
