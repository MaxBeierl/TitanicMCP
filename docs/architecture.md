# Architecture Overview

## Context
This project should solve the following assignment, given in German
> 1. Du bist Mitglied in einem neu gegründetem MLOps Team
> 2. Euer Produkt ist ein in Python geschriebener MCP Server
> 3. Über den MCP Server sollen von anderen Teams betriebene AI-Agents in der Lage sein, mit einer Datenbank zu interagieren
> 4. Eine out \[of\] the box nutzbare Datenbank kann hier bezogen werden: [Titanic Datensatz](../data/titanic.db)
>
> Aufgabe:
> Programmiere diesen Server mit einem Technologie Stack deiner Wahl.
>
> Es soll so weit entwickelt werden, dass er bereit für die Produktivierung ist.
>
> Nutze dazu etwa 8h \[d\]einer Zeit.


## Assumptions
- analytical dataset, therefore MCP is read-only
- a containerized, stateless application gives sufficient freedom for later production deployment
- since the data never changes while the server runs, every instance can contain its own copy of the database and the server can scale horizontally (see open issue on the packaged SQLite database)
- the server will be deployed in a zero trust environment
- no table/row level security required; everybody with access to the MCP server has access to all data in the database


## Requirements

### Production Ready
- cloud native: containerized, stateless, scalable
- observability: logging, metrics, tracing
- security: authentication, authorization
- testability: include unit tests, integration tests, end-to-end tests; run in CI; build testable code
- extensible: the server must be extensible to support new metrics, dimensions and operators; the interface must stay stable while the data model grows

## Constraints
- for the first demo, a common laptop must be sufficient as a runtime
- Technology stack, as decided in the ADRs:
  - MCP layer: FastMCP ([ADR 0002](./adrs/0002-use-fastmcp-as-mcp-layer.md))
  - Validation and typed input: generated Pydantic models ([ADR 0003](./adrs/0003-generate-pydantic-models-from-json-schema.md))
  - Query builder and data access: SQLAlchemy ([ADR 0005](./adrs/0005-use-sqlalchemy-core-as-query-builder.md), [ADR 0006](./adrs/0006-use-sqlalchemy-engine-for-data-access.md))
  - Tracing: OpenTelemetry ([ADR 0008](./adrs/0008-use-opentelemetry-traces-for-observability.md))
- The first version uses a dummy authentication that accepts every request ([ADR 0009](./adrs/0009-use-dummy-authentication-for-the-first-version.md)). It must not run in a shared or production environment.
- SQL must be standard SQL, to avoid vendor lock-in.

## Solution Architecture
The server has one MCP tool, `query` (see [ADR 0001](./adrs/0001-use-single-query-tool-for-mcp-interface.md)). The JSON schema in [api/schema.json](../api/schema.json) defines the tool input. We define the API first and then implement it.

### Components
| Component | Responsibility |
|---|---|
| MCP layer | Exposes the `query` tool. Publishes a tool schema that FastMCP builds from the generated models. Handles transport, authentication and error responses. |
| Validator | The Pydantic models generated from the JSON schema. FastMCP validates the tool input with them before our code runs. Rejects all invalid input before any query runs. Gives typed access to the input. |
| Query builder | Translates the typed input into a parameterized SQLAlchemy statement. Holds the SQL expression for each metric and dimension. Agents never send SQL. |
| Data access | Runs the statement on a read-only SQLAlchemy connection. Applies the timeout and the row limit. Returns rows. |

Each component gets its dependencies through its constructor (dependency injection). Tests can then replace the database or the validator with a fake.

### Request flow
1. An agent calls `query` with `metrics`, `group_bys` and `filters`.
2. The MCP layer authenticates the caller.
3. The validator checks the input and builds the model. On failure, the server returns a structured error and does not touch the database.
4. The query builder creates the SQL statement and its parameters.
5. Data access runs the statement and returns the rows.
6. The MCP layer returns the result to the agent.

### Deployment
- One container image. The application is stateless, so we can run several replicas.
- The database file is read-only. For the demo, the image contains it or a read-only volume provides it.
- The container writes logs to stdout. It exports traces with OpenTelemetry, configured through `OTEL_*` environment variables.
- CI runs the unit tests, the integration tests and the end-to-end tests, and builds the image.

### Single source of truth
The JSON schema holds the names of all metrics and dimensions. The query builder holds their meaning (the SQL). A test must check that both lists are equal, so that no second list can drift.

### Changing the API
The Pydantic models in `src/titanic_mcp/models.py` are generated from `api/schema.json`. After every schema change, generate them again and commit both files:

```bash
uv run datamodel-codegen
```

A pre-commit hook and a CI step run `uv run datamodel-codegen --check`. They fail if the committed models do not match the schema.

### Testing strategy
CI runs all pre-commit hooks (lint, format, type check, lockfile, generated models) and then all tests with `pytest`. The tests run in the process, without a network or a container. `create_server` gets its handler and its token verifier through its parameters, so tests replace them with a mock or a fake.

#### API tests
The API is the contract with the agents. One shared set of test data checks every form of it.

- Test data: [tests/data/schema](../tests/data/schema) has one JSON file per case, in `valid/` and `invalid/`. The file name says what the case checks, for example `comparison_with_null.json`. Every new rule in the schema needs a new invalid case. `tests/titanic_mcp/conftest.py` gives the cases to the tests as the parameters `valid_case` and `invalid_case`.
- JSON Schema compliance ([test_schema.py](../tests/test_schema.py)): `api/schema.json` is a valid JSON Schema (draft 2020-12). It accepts every valid case and rejects every invalid case.
- Pydantic models ([test_models.py](../tests/titanic_mcp/test_models.py)): the generated models accept and reject the same cases. This shows that the generator kept every rule of the schema.
- Published schema ([test_published_schema.py](../tests/titanic_mcp/test_published_schema.py)): the schema that FastMCP publishes accepts and rejects the same cases.
- Descriptions for tool discovery ([test_published_descriptions.py](../tests/titanic_mcp/test_published_descriptions.py)): agents pick and fill the tool by its descriptions. The published tool description and field descriptions must equal those in `api/schema.json`. This test also fails when a top-level field is added or renamed in the schema, but not in the tool.

#### Server tests
These tests use the real server from `create_server`. The FastMCP in-memory client tests the MCP protocol. The Starlette test client sends HTTP requests to the app, because the in-memory client skips authentication.

- Tool call ([test_tool_call.py](../tests/titanic_mcp/test_tool_call.py)): the handler gets a typed `Query` and its rows come back as structured content. No invalid case reaches the handler, and the agent gets a tool error. A tool call without a session works (stateless HTTP).
- Authentication ([test_auth.py](../tests/titanic_mcp/test_auth.py)): a request without a token or with a rejected token gets HTTP 401. The dummy verifier accepts any token and writes a warning at start-up.
- Tracing ([test_tracing.py](../tests/titanic_mcp/test_tracing.py)): a tool call creates the span `tools/call query`. The test collects spans with an in-memory exporter.

#### Not covered yet
- Query builder and data access: not implemented yet. They need unit tests and integration tests against `data/titanic.db`.
- End-to-end test: start the container and call the tool over HTTP. This also covers the wiring in `__main__.py`.

## Open issues

### To check
- Transport: stdio or streamable HTTP. A zero trust deployment needs HTTP. Check FastMCP's stateless HTTP mode for scaling.
- Real authentication and authorization mechanism (identity provider, token format, scopes). Needs an ADR before production use. See [ADR 0009](./adrs/0009-use-dummy-authentication-for-the-first-version.md).
- Observability: logs and metrics. Traces are decided in [ADR 0008](./adrs/0008-use-opentelemetry-traces-for-observability.md).
- Definition of each metric and dimension: null handling, `age_group` thresholds, result for an empty group.
- Output format of `query`, row limit and query timeout.
- Format of validation errors.
- Migration path from SQLite to a server database, if the project grows.

### final
- Missing values: some data is unknown, for example sex or age. We must define how the server treats these values and the edge cases that result, for example in filters and metrics. This needs clarification with the domain experts. See [ADR 0001](./adrs/0001-use-single-query-tool-for-mcp-interface.md).
- Pagination of results: not a priority for the current size of the dataset. Larger databases need it, so that results fit the context of the agents and can be processed by the server, the consumers and the network.
- Query timeouts: not a priority for the current size of the dataset. Larger databases need them, to protect the server from long-running queries. Alerting for those should be established, so that the team can investigate and optimize the queries or the database.
- Packaged SQLite database: every instance contains its own copy of the database. With horizontal scaling, the copies cannot be kept consistent. This architecture therefore rules out write operations. If writes become necessary, we need a central datastore.
- Error contract: not defined yet. When a request fails, the server must send a meaningful response, so that the caller can correct itself. The contract must define, for example, the error types, the structure of the response and how it points to the invalid part of the input.
- Pipelines: right now, only basic checks (pre-commit, tests) are in place. The pipeline could be extended to include security checks, dependency audits, code quality checks and other quality gates like agentic reviews. The pipeline should also build the container image and push it to a registry.

## Architecture Design Decisions (ADRs)
Can be found in [docs/adrs](./adrs). Due to scope of the project a simplified structure is used. For further explanation, refer to th e [ADR skill](../../../.claude/skills/adr/SKILL.md).
