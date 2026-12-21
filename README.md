# Titanic MCP

An MCP server that lets AI agents query the Titanic passenger database through one `query` tool. For the requirements and the design, see [docs/architecture.md](docs/architecture.md).

## Get to know the project

1. Read [docs/architecture.md](docs/architecture.md) for the context, the requirements and the solution.
2. Run `scripts/demo.sh` (see [Quick start](#quick-start)) and send your own tool calls with curl, or connect an agent (see [Connect to the server](#connect-to-the-server)).
3. Read the [ADRs](docs/adrs) and the [tests](tests) to see the design decisions and their trade-offs.
4. See how AI was used in [docs/ai_usage/development_concept.md](docs/ai_usage/development_concept.md).

## Notes for the reviewer

- Time: I used about 12 hours, not the suggested 8.
- Git history: the commit hygiene is poor. Some commits mix many changes, and the messages are short. In a team, I use small commits with clear messages and pull requests.
- Dependencies: the `analysis` group (DuckDB, pandas, Jupyter) is only for the notebooks in [adhoc_analysis](adhoc_analysis). I used DuckDB and pandas for the first data exploration because I know them well. The runtime image does not contain them. A smaller notebook could remove them.

## Quick start

You need a running Docker with the Compose plugin (`docker compose`) and `jq`. Run these commands from the repository root:

```
scripts/check.sh    # run pre-commit and the tests on the working tree
scripts/e2e.sh      # start the runtime image and call it over HTTP
scripts/serve.sh    # start the server on port 8000
scripts/demo.sh     # start the server on port 8000 with Jaeger for traces
scripts/build.sh    # build the images only; the scripts above do this already
```

- `check.sh` passes extra arguments to pytest, for example `scripts/check.sh -q`.
- `serve.sh` passes extra arguments to `docker run`, for example `-e OTEL_EXPORTER_OTLP_ENDPOINT=<url>`.
- `demo.sh` passes extra arguments to `docker compose up`, for example `--force-recreate`. It sends a tool call for each file in `tests/data/input_schema/valid`, and one invalid call; to see their traces, open the Jaeger UI at http://localhost:16686 and select the service `titanic-mcp`.
- `build.sh` takes an optional target: `ci`, `runtime` or `all` (default), for example `scripts/build.sh ci`.

Without Docker, use [uv](https://docs.astral.sh/uv/): `uv run pytest`, `uv run pre-commit run --all-files` and `uv run python -m titanic_mcp`. The notebooks need the `analysis` group: `uv run --group analysis jupyter notebook`.

## Connect to the server

The server speaks MCP over streamable HTTP at `/mcp` and needs a bearer token. For now, it accepts every token ([ADR 0009](docs/adrs/0009-use-dummy-authentication-for-the-first-version.md)). The agent finds the `query` tool and its parameters through MCP; it needs no other documentation.

Configuration for MCP clients:

```json
{
  "mcpServers": {
    "titanic": {
      "type": "http",
      "url": "http://localhost:8000/mcp",
      "headers": {"Authorization": "Bearer <token>"}
    }
  }
}
```

Python, with the FastMCP client:

```python
import asyncio

from fastmcp import Client
from fastmcp.client.auth import BearerAuth


async def main():
    async with Client("http://localhost:8000/mcp", auth=BearerAuth("<token>")) as client:
        result = await client.call_tool(
            "query", {"metrics": ["survival_rate"], "group_bys": ["pclass"]}
        )
        print(result.structured_content)


asyncio.run(main())
```

curl, with a plain JSON-RPC request. The response is a server-sent event; its `data:` line holds the result:

```
curl -s http://localhost:8000/mcp \
  -H 'Authorization: Bearer <token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
       "params": {"name": "query", "arguments": {"metrics": ["survival_rate"], "group_bys": ["pclass"]}}}'
```

To send the content of a file, for example a test input, as the tool arguments, let `jq` build the request. Then `sed` takes the `data:` line out of the event, and `jq` prints the result:

```
jq -c '{jsonrpc: "2.0", id: 1, method: "tools/call", params: {name: "query", arguments: .}}' \
    tests/data/input_schema/valid/filter_eq.json |
  curl -s http://localhost:8000/mcp \
    -H 'Authorization: Bearer <token>' \
    -H 'Content-Type: application/json' \
    -H 'Accept: application/json, text/event-stream' \
    -d @- |
  sed -n 's/^data: //p' |
  jq '.result.structuredContent'
```

`GET /health` needs no token. It returns 200 when the server can read the database, else 503.

## Project structure

| Path | Content |
|---|---|
| [api](api) | The contract: [input_schema.json](api/input_schema.json) for the tool input and [output_schema.json](api/output_schema.json) for its result. The code follows them. |
| [src/titanic_mcp](src/titanic_mcp) | The server. `models` holds the Pydantic models generated from `api`; do not edit them by hand. `query_engine` translates a query into SQL and runs it. |
| [tests](tests) | Tests, with shared test data in `tests/data`. `tests/data/sql_expressions` and `tests/data/expected_output` hold the expected SQL and the expected result for each valid input. |
| [data](data) | The SQLite database. |
| [docs](docs) | [Architecture](docs/architecture.md), [testing strategy](docs/testing.md), [decision records](docs/adrs) and [how we work with AI](docs/ai_usage/development_concept.md). |
| [adhoc_analysis](adhoc_analysis) | Notebooks for exploring the data and for reviewing the query test cases. They are not part of the product. |
| [scripts](scripts) | Helper scripts for the container workflows above. |
| [Dockerfile](Dockerfile) | Builds the runtime image and the CI image. |
| [compose.yaml](compose.yaml) | Local demo: the server with Jaeger. Not for deployment. |

## Generated models

After a change to `input_schema.json` or `output_schema.json`, regenerate the models with `uv run datamodel-codegen`. Pre-commit and CI fail if the models do not match the schemas.
