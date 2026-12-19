# Titanic MCP

An MCP server that lets AI agents query the Titanic passenger database through one `query` tool. For the requirements and the design, see [docs/architecture.md](docs/architecture.md).

## Quick start

Docker must run. Run these commands from the repository root:

```
scripts/check.sh    # run pre-commit and the tests on the working tree
scripts/serve.sh    # start the server on port 8000
scripts/build.sh    # build the images only; the two scripts above do this already
```

- `check.sh` passes extra arguments to pytest, for example `scripts/check.sh -q`.
- `serve.sh` passes extra arguments to `docker run`, for example `-e OTEL_EXPORTER_OTLP_ENDPOINT=<url>`.
- `build.sh` takes an optional target: `ci`, `runtime` or `all` (default), for example `scripts/build.sh ci`.

Without Docker, use [uv](https://docs.astral.sh/uv/): `uv run pytest`, `uv run pre-commit run --all-files` and `uv run python -m titanic_mcp`.

## Project structure

| Path | Content |
|---|---|
| [api](api) | The contract: [input_schema.json](api/input_schema.json) for the tool input and [output_schema.json](api/output_schema.json) for its result. The code follows them. |
| [src/titanic_mcp](src/titanic_mcp) | The server. `models` holds the Pydantic models generated from `api`; do not edit them by hand. `query_engine` translates a query into SQL and runs it. |
| [tests](tests) | Tests, with shared test data in `tests/data`. `tests/data/sql_expressions` holds the expected SQL for each valid input. |
| [data](data) | The SQLite database. |
| [docs](docs) | Architecture and [decision records](docs/adrs). |
| [adhoc_analysis](adhoc_analysis) | Notebooks for exploring the data. They are not part of the product. |
| [scripts](scripts) | Helper scripts for the container workflows above. |
| [Dockerfile](Dockerfile) | Builds the runtime image and the CI image. |

## Generated models

After a change to `input_schema.json` or `output_schema.json`, regenerate the models with `uv run datamodel-codegen`. Pre-commit and CI fail if the models do not match the schemas.
