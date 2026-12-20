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
- no table/row level security required; everybody with access to the MCP server has access to all data in the database; therefore the server needs authentication, but no authorization


## Requirements

- Discoverable API: agents must discover the API and its parameters without external documentation.

### Production Ready
- API: typed and validated input and output, API-first approach, stable interface, defined in a single source of truth
- cloud native: containerized, stateless, scalable
- observability: logging, metrics, tracing
- security: authentication, read-only database connection; no authorization (see assumptions)
- testability: include unit tests, integration tests, end-to-end tests; run in CI; build testable code
- extensible: the server must be extensible to support new metrics, dimensions and operators; the interface must stay stable while the data model grows

### Domain specific questions
The meaning of each metric and dimension is a domain question. The domain experts must answer it; the code only implements the answer. Example: the age groups of `age_group`.

| Group | Age in years |
|---|---|
| child | less than 18 |
| adult | 18 or more, less than 60 |
| senior | 60 or more |
| unknown | age is unknown; the API shows this group as `null`, as for all unknown values |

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
The server has one MCP tool, `query` (see [ADR 0001](./adrs/0001-use-single-query-tool-for-mcp-interface.md)). The JSON schema in [api/input_schema.json](../api/input_schema.json) defines the tool input. [api/output_schema.json](../api/output_schema.json) defines its result ([ADR 0007](./adrs/0007-define-output-schema-for-query-tool.md)). We define the API first and then implement it.

### Components
| Component | Responsibility |
|---|---|
| MCP layer | Exposes the `query` tool. Publishes the input and output schemas that FastMCP builds from the generated models. The output model validates the result. Handles transport, authentication and error responses. Masks the details of unexpected errors. Serves `GET /health` without a token. |
| Validator | The Pydantic models generated from the JSON schema. FastMCP validates the tool input with them before our code runs. Rejects all invalid input before any query runs. Gives typed access to the input. |
| Query builder | Translates the typed input into a parameterized SQLAlchemy statement. Holds the SQL expression for each metric and dimension. Agents never send SQL. |
| Data access | Runs the statement on a read-only SQLAlchemy connection. Applies the timeout and the row limit. Returns rows. |

The query builder and data access live in [src/titanic_mcp/query_engine](../src/titanic_mcp/query_engine):

| Class | Responsibility |
|---|---|
| `PASSENGERS` (`source.py`) | One flat row per passenger. Holds the joins, the null cleanup and the derived columns, for example `age_group`. Only this part knows the tables. |
| `MetricMapper`, `DimensionMapper`, `FilterMapper` | Map each metric, dimension and filter condition to a SQLAlchemy expression on `PASSENGERS`. |
| `QueryMapper` | Combines the three mappers into one `SELECT` statement. The mappers are optional constructor arguments; without them, it creates the default mappers. |
| `QueryEngine` | The handler of the `query` tool. Gets the mapper and a SQLAlchemy engine through its constructor. Only the engine knows the backend; all other code is backend agnostic. Runs the statement and validates each row with the output model. `is_healthy` reads the source tables for the health check. |
| `create_default_query_engine` | Factory with the database path as its only parameter. Creates a `QueryEngine` with the default mappers and an engine that opens the database read-only, by default `data/titanic.db`. `__main__.py` calls only this factory. |

The derived columns are in a subquery, so `GROUP BY` refers to a plain column. If `GROUP BY` repeated an expression with bound parameters, strict databases would reject the statement.

#### Dependencies of the classes

The diagram shows the objects that `__main__.py` connects in the running server. The box shows the package `query_engine`.

```mermaid
classDiagram
    class FastMCP {
        <<FastMCP>>
        +query(metrics, group_bys, filters) QueryResult
    }
    class AllowAllVerifier {
        +verify_token(token) AccessToken
    }
    class Engine {
        <<SQLAlchemy>>
    }
    namespace query_engine {
        class QueryEngine {
            +call(query) list~Row~
            +is_healthy() bool
        }
        class QueryMapper {
            +map(query) Select
        }
        class MetricMapper {
            +map(metric) ColumnElement
        }
        class DimensionMapper {
            +map(dimension) ColumnElement
        }
        class FilterMapper {
            +map(filters) list~ColumnElement~
            +condition(condition) ColumnElement
        }
        class PASSENGERS {
            <<subquery>>
        }
    }
    FastMCP --> QueryEngine : handler, is_healthy
    FastMCP --> AllowAllVerifier : auth
    QueryEngine --> QueryMapper : mapper
    QueryEngine --> Engine : engine
    QueryMapper --> MetricMapper : metrics
    QueryMapper --> DimensionMapper : dimensions
    QueryMapper --> FilterMapper : filters
    FilterMapper --> DimensionMapper : dimensions
    QueryMapper ..> PASSENGERS
    MetricMapper ..> PASSENGERS
    DimensionMapper ..> PASSENGERS
```

Solid arrows show injected dependencies, labelled with the parameter. Dashed arrows show the use of the module constant `PASSENGERS`.

Each component gets its dependencies through its constructor (dependency injection). Tests can then replace the database or the validator with a fake.

### Request flow
1. An agent calls `query` with `metrics`, `group_bys` and `filters`.
2. The MCP layer authenticates the caller.
3. The validator checks the input and builds the model. On failure, the server returns a structured error and does not touch the database.
4. The query builder creates the SQL statement and its parameters.
5. Data access runs the statement and returns the rows.
6. The MCP layer returns the result to the agent.

The graph shows the data of each step. The arrows show the step number and the classes that transform the data.

```mermaid
flowchart TD
    agent([Agent])
    request["HTTP request<br/>JSON-RPC tools/call with bearer token"]
    arguments["Tool arguments<br/>JSON"]
    query["Query<br/>Pydantic model"]
    subgraph query_engine
        statement["Select<br/>SQLAlchemy statement with bound parameters"]
        result_set["Result set<br/>SQLAlchemy rows"]
        rows["list[Row]<br/>Pydantic models"]
    end
    query_result["QueryResult<br/>Pydantic model"]
    response["HTTP response<br/>JSON-RPC result with structuredContent"]
    error["Tool error<br/>validation details"]

    agent -->|"1: MCP client of the agent"| request
    request -->|"2: FastMCP, AllowAllVerifier"| arguments
    arguments -->|"3: FastMCP"| query
    arguments -.->|"3: invalid input"| error
    query -->|"4: QueryMapper, MetricMapper, DimensionMapper, FilterMapper"| statement
    statement -->|"5: QueryEngine, SQLAlchemy Engine"| result_set
    result_set -->|"5: QueryEngine"| rows
    rows -->|"6: query tool"| query_result
    query_result -->|"6: FastMCP"| response
```

### Deployment
- One container image. The application is stateless, so we can run several replicas.
- The database file is read-only. For the demo, the image contains it or a read-only volume provides it.
- The [Dockerfile](../Dockerfile) builds the image. The container writes logs to stdout. It exports traces with OpenTelemetry, configured through `OTEL_*` environment variables. Tracing is off by default; to enable it, the deployment sets `OTEL_TRACES_EXPORTER=otlp` and `OTEL_EXPORTER_OTLP_ENDPOINT`. [compose.yaml](../compose.yaml) shows this with Jaeger, for local use only.
- The platform probes `GET /health`. It returns 503 when the server cannot read the database.
- `TITANIC_MCP_DATABASE` sets the path of the database file. The image sets it; without it, the server uses `data/titanic.db` in the working directory.
- CI runs the unit tests, the integration tests and the end-to-end test, and builds the image.

### Single source of truth
The input schema holds the names of all metrics and dimensions. The output schema repeats them as row columns; a test checks that the names and the dimension values are equal. The query builder holds their meaning (the SQL). A test must check that both lists are equal, so that no second list can drift.

### Changing the API
The Pydantic models in `src/titanic_mcp/models/` are generated from the schemas in `api/`, one module per schema. After every schema change, generate them again and commit the schema and the models:

```bash
uv run datamodel-codegen
```

A pre-commit hook and a CI step run `uv run datamodel-codegen --check`. They fail if the committed models do not match the schema.

### Testing strategy
CI first builds the image from the [Dockerfile](../Dockerfile). The `ci` stage adds the dev tools to the same base as the shipped image. CI pushes it to the GitHub container registry, and the check job runs as a container job in this image. CI runs all pre-commit hooks (lint, format, type check, lockfile, generated models) and then all tests with `pytest`. The tests run in the process, without a network. Only the end-to-end test starts the application container. `create_server` gets its handler and its token verifier through its parameters, so tests replace them with a mock or a fake.

#### API tests
The API is the contract with the agents. One shared set of test data checks every form of it.

- Test data: [tests/data/input_schema](../tests/data/input_schema) (input) and [tests/data/output_schema](../tests/data/output_schema) (output) have one JSON file per case, in `valid/` and `invalid/`. The file name says what the case checks, for example `embarked_code_instead_of_town.json`. Every new rule in a schema needs a new invalid case. `tests/conftest.py` gives the cases of one schema to the tests as the parameters `valid_input`, `invalid_input`, `valid_output` and `invalid_output`. Tests that are the same for both schemas use `valid_case` and `invalid_case`; these give the schema name and the case.
- JSON Schema compliance ([test_schema.py](../tests/test_schema.py)): both files in `api/` are valid JSON Schemas (draft 2020-12). Each accepts its valid cases and rejects its invalid cases. The output row columns and dimension values equal those of the input schema.
- Pydantic models ([test_models.py](../tests/titanic_mcp/test_models.py)): the generated input and output models accept and reject the same cases. This shows that the generator kept every rule of the schema.
- Published schema ([test_published_schema.py](../tests/titanic_mcp/test_published_schema.py)): the input and output schemas that FastMCP publishes accept and reject the same cases.
- Descriptions for tool discovery ([test_published_descriptions.py](../tests/titanic_mcp/test_published_descriptions.py)): discoverability is part of the contract, and this test covers it. Agents pick and fill the tool by its descriptions, and read the result by the descriptions of its columns. The published tool description and the field descriptions must equal those in `api/input_schema.json`. The published result description and the column descriptions must equal those in `api/output_schema.json`. A test also fails when a top-level field is added or renamed in a schema, but not in the tool. When you add a field or a column, give it a description and keep this test green.

#### Server tests
These tests use the real server from `create_server`. The FastMCP in-memory client tests the MCP protocol. The Starlette test client sends HTTP requests to the app, because the in-memory client skips authentication.

- Tool call ([test_tool_call.py](../tests/titanic_mcp/test_tool_call.py)): the handler gets a typed `Query` and its rows come back as structured content, without columns that the caller did not request. A row outside the output schema gives a tool error. The agent does not see the details of an unexpected error. No invalid case reaches the handler, and the agent gets a tool error. A tool call without a session works (stateless HTTP).
- Authentication ([test_auth.py](../tests/titanic_mcp/test_auth.py)): a request without a token or with a rejected token gets HTTP 401. The dummy verifier accepts any token and writes a warning at start-up.
- Health ([test_health.py](../tests/titanic_mcp/test_health.py)): `GET /health` needs no token and gives 200 or 503, as the check says.
- Tracing ([test_tracing.py](../tests/titanic_mcp/test_tracing.py)): a tool call creates the span `tools/call query`. The span contains the authenticated caller as `enduser.id`; FastMCP sets it. It also contains the names of the metrics, group-by dimensions and filter dimensions, but no filter values. With the real query engine, the span `query engine` is a child of the tool span; its SQL text contains no filter values. The tests wrap the handler with `traced_handler`, as the entry point does. The test collects spans with an in-memory exporter.

#### Query engine tests
The tests are in [tests/titanic_mcp/query_engine](../tests/titanic_mcp/query_engine).

- Mappers: the tests read every metric, every dimension and every combination of condition variant, operator and value from the generated models. An extension of the API thus extends the tests, and a value type without test values fails the test. Separate tests check how null values are matched.
- SQL statements ([test_mapper.py](../tests/titanic_mcp/query_engine/test_mapper.py)): for each valid input in `tests/data/input_schema/valid`, [tests/data/sql_expressions](../tests/data/sql_expressions) has the expected SQL in a file with the same name. The test renders generic ANSI SQL and ignores layout differences.
- Integration ([test_engine.py](../tests/titanic_mcp/query_engine/test_engine.py)): the query engine runs every valid input against `data/titanic.db`, with known counts for the metrics and the unknown values. The engine of the default query engine cannot write to the database. The query engine is healthy with the database and unhealthy without it.

#### Tests per step (to discuss)
The table maps the steps of the [request flow](#request-flow) to the tests that check them.

| Step | Transformation | Tests |
|---|---|---|
| 1 | The agent builds the request | API tests: published schema and descriptions. End-to-end test: tool list. The agent itself is not tested. |
| 2 | Authentication | Server test: `test_auth.py`. End-to-end test: request without a token. |
| 3 | JSON to `Query` | API tests: `test_schema.py`, `test_models.py`, `test_published_schema.py`. Server test: `test_tool_call.py` (invalid input does not reach the handler). |
| 4 | `Query` to `Select` | Unit tests: `test_metrics.py`, `test_dimensions.py`, `test_filters.py`, `test_mapper.py` (expected SQL). |
| 5 | `Select` to `list[Row]` | Integration test: `test_engine.py` on `data/titanic.db`. |
| 6 | `list[Row]` to the response | API tests: output cases of `test_models.py`, `test_published_descriptions.py`. Server test: `test_tool_call.py`. |
| 1 to 6 | All steps | End-to-end test: one tool call. Server test: `test_tracing.py`. |

To discuss:
- Step 1 has only indirect tests. A test with a real agent could show if the descriptions are sufficient to pick and fill the tool.
- Steps 2 and 3 run inside FastMCP. Our tests check its behaviour through the public interface, not its code.

#### End-to-end test
[scripts/e2e.sh](../scripts/e2e.sh) starts the runtime image and calls it over HTTP: the health check, a request without a token (401), the tool list with the documentation of the tool, and a tool call for each valid test input of the input schema (new files apply at once). This covers the image and the wiring in `__main__.py`. CI runs it after it builds the runtime image.

## Open issues

### To check
- Real authentication mechanism (identity provider, token format). Needs an ADR before production use. See [ADR 0009](./adrs/0009-use-dummy-authentication-for-the-first-version.md).
- Definition of each metric and dimension: null handling, result for an empty group. For the answered questions, see [Domain specific questions](#domain-specific-questions).
- Migration path from SQLite to a server database, if the project grows.

### final
- Missing values: some data is unknown, for example sex or age. We must define how the server treats these values and the edge cases that result, for example in filters and metrics. This needs clarification with the domain experts. See [ADR 0001](./adrs/0001-use-single-query-tool-for-mcp-interface.md).
- Pagination of results: not a priority for the current size of the dataset. Larger databases need it, so that results fit the context of the agents and can be processed by the server, the consumers and the network.
- Packaged SQLite database: every instance contains its own copy of the database. With horizontal scaling, the copies cannot be kept consistent. This architecture therefore rules out write operations. If writes become necessary, we need a central datastore.
- Error contract: not defined yet. When a request fails, the server must send a meaningful response, so that the caller can correct itself. The contract must define, for example, the error types, the structure of the response and how it points to the invalid part of the input.
- Observability: traces exist ([ADR 0008](./adrs/0008-use-opentelemetry-traces-for-observability.md)). Still open:
  - Logs: structured JSON logs with the trace ID in each entry, so that logs and traces can be correlated. Today the logs are plain text.
  - Metrics: request count, latency and error rate, for example as OpenTelemetry metrics through the same exporter.
  - The server does not flush the open span batch when it stops. The last spans can be lost.
  - Alerting on error rate and latency, when the runtime is known.
- Liveness and readiness: we must decide which probe uses `GET /health`. With the packaged SQLite database, a failed check means that the instance is broken, so a liveness probe can use it. With a central database, an outage of the database would then restart all replicas; a separate readiness probe is necessary. For now, there is no readiness probe.
- Load from many callers: the server has no rate limit, no concurrency limit and no query timeout. With the current dataset, every query is fast and small. We do not build what we do not need; we add a limit only when we observe a problem in production. Easy fixes:
  - Rate limit, preferably in the gateway of the platform; else in the server, per caller with `get_client_id`:
    ```python
    server.add_middleware(RateLimitingMiddleware(max_requests_per_second=10))
    ```
  - Concurrency limit; Uvicorn then answers with 503:
    ```python
    server.run(transport="http", stateless_http=True, uvicorn_config={"limit_concurrency": 100})
    ```
  - Query timeout, for a server database, for example PostgreSQL:
    ```python
    create_engine(url, connect_args={"options": "-c statement_timeout=5s"})
    ```
- Delivery pipeline: the target runtime is not known, so there is no delivery pipeline. CI builds and tests the runtime image, but does not publish it. When the runtime is known, we need:
  - a push of the runtime image to a registry, tagged with the version and the commit
  - deployment manifests for the runtime (for example a Helm chart), with the health probe, resources and replicas
  - configuration and secrets per environment, for example the OTLP endpoint and the identity provider
  - stages with promotion, for example dev, staging and production, with the end-to-end test against each stage
- Quality gates: CI runs pre-commit and the tests only. Missing: a vulnerability scan of the image (for example Trivy), a dependency audit (for example pip-audit), automated dependency updates (for example Renovate) and other gates, for example agentic reviews.

## Architecture Design Decisions (ADRs)
Can be found in [docs/adrs](./adrs). Due to scope of the project a simplified structure is used. For further explanation, refer to th e [ADR skill](../../../.claude/skills/adr/SKILL.md).
