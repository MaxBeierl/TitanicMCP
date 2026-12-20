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
- Derived data is of interest for the agent, e.g. the survival rate per age group, not the raw data of each passenger (adding raw data access later is easy).
- Most questions can be answered by a combination of metrics, dimensions and filters.

## Requirements

- Expose (at least one) MCP tool that lets agents query the Titanic passenger database with analytical questions, e.g. "What is the survival rate per age group?".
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
  - MCP layer: FastMCP ([ADR 0002](./adrs/0002-use-fastmcp-as-mcp-layer.md)), stateless streamable HTTP ([ADR 0004](./adrs/0004-use-stateless-http-mode.md))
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
| Query engine | Translates the typed input into a parameterized SQLAlchemy statement and runs it on a read-only connection. Holds the SQL expression for each metric and dimension. Agents never send SQL. |
| Cross-cutting | `auth.py` (dummy token verifier), `health.py` (`GET /health`), `tracing.py` (wrappers that add spans; no tracing code in the control flow). `__main__.py` connects all parts. |

The query engine lives in [src/titanic_mcp/query_engine](../src/titanic_mcp/query_engine):

| Class | Responsibility |
|---|---|
| `PASSENGERS` (`source.py`) | One flat row per passenger, as a subquery. Holds the joins, the null cleanup and the derived columns, for example `age_group`. Only this part knows the tables. `GROUP BY` then refers to plain columns, which strict databases require. |
| `MetricMapper`, `DimensionMapper`, `FilterMapper` | Map each metric, dimension and filter condition to a SQLAlchemy expression on `PASSENGERS`. |
| `QueryMapper` | Combines the three mappers into one `SELECT` statement. The mappers are optional constructor arguments; without them, it creates the default mappers. |
| `QueryEngine` | The handler of the `query` tool. Gets the mapper and a SQLAlchemy engine through its constructor. Only the engine knows the backend; all other code is backend agnostic. Runs the statement and validates each row with the output model. `is_healthy` reads the source tables for the health check. |
| `create_default_query_engine` | Factory with the database path as its only parameter, by default `data/titanic.db`. Creates a `QueryEngine` with the default mappers and a traced engine that opens the database read-only. |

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

Each component gets its dependencies through its constructor or factory (dependency injection). Tests can then replace the handler, the token verifier, the mappers or the database engine.

### Request flow
1. An agent calls `query` with `metrics`, `group_bys` and `filters`.
2. The MCP layer authenticates the caller.
3. The validator checks the input and builds the model. On failure, the server returns a tool error with the validation details and does not touch the database.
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
- The [Dockerfile](../Dockerfile) builds the image. `TITANIC_MCP_DATABASE` sets the database path; without it, the server uses `data/titanic.db` in the working directory.
- Logs go to stdout. Tracing is off by default; `OTEL_TRACES_EXPORTER=otlp` and `OTEL_EXPORTER_OTLP_ENDPOINT` enable it. [compose.yaml](../compose.yaml) shows this with Jaeger, for local use only.
- `GET /health` returns 503 when the server cannot read the database.

### Single source of truth
The input schema holds the names of all metrics and dimensions. The output schema repeats them as row columns, and the query engine holds their meaning (the SQL). Tests check that the output schema has the same names and dimension values as the input schema, and that the query engine maps every metric and dimension of the input schema.

### Changing the API
The Pydantic models in `src/titanic_mcp/models/` are generated from the schemas in `api/`, one module per schema. After every schema change, run `uv run datamodel-codegen` and commit the schema and the models. Pre-commit (locally and in CI) runs `uv run datamodel-codegen --check` and fails if they do not match.

### Testing strategy
CI runs all pre-commit hooks and all tests, and an end-to-end test against the runtime image. The API tests check the schemas, the generated models and the published tool with one shared set of test cases. The query engine tests derive their cases from the generated models, so an API extension extends the tests. For the details and the mapping of tests to the request flow, see [testing.md](testing.md).

## Open issues

### Domain
- Missing values and metric definitions: how unknown values (for example sex or age) behave in filters and metrics, and the result for an empty group. The domain experts must decide. See [Domain specific questions](#domain-specific-questions) and [ADR 0001](./adrs/0001-use-single-query-tool-for-mcp-interface.md).

### API
- Error contract: not defined. A failed request must tell the caller what to correct: error types, response structure and the invalid part of the input.
- Pagination: not necessary for the current dataset. Larger databases need it, so that results fit the context of the agent.

### Data and scaling
- Packaged SQLite: each instance has its own copy, so writes are not possible with horizontal scaling. Writes or a larger dataset need a central database and a migration path.
- No data quality checks: the database is assumed to be correct and all data can be exposed to the users. Example: 15 passengers have a fare of 0, and `average_fare` includes them. Whether these are free tickets or missing values is a question for the domain experts.
- Load from many callers: no rate limit, concurrency limit or query timeout. Every query is small and fast today. We do not build what we do not need; we add a limit when production shows a problem. Easy fixes:
  - rate limit, preferably in the gateway, else per caller: `server.add_middleware(RateLimitingMiddleware(max_requests_per_second=10))`
  - concurrency limit (Uvicorn answers 503): `uvicorn_config={"limit_concurrency": 100}` in `server.run(...)`
  - query timeout on a server database, for example PostgreSQL: `connect_args={"options": "-c statement_timeout=5s"}`

### Operations
- Authentication: the dummy verifier must be replaced (identity provider, token format). Needs an ADR before production. See [ADR 0009](./adrs/0009-use-dummy-authentication-for-the-first-version.md).
- Observability: traces exist ([ADR 0008](./adrs/0008-use-opentelemetry-traces-for-observability.md)). Missing: structured JSON logs with the trace ID, metrics (request count, latency, error rate), alerting, and a flush of open spans when the server stops.
- Health probes: `GET /health` can be the liveness probe with the packaged SQLite. With a central database, a database outage would restart all replicas, so a separate readiness probe is then necessary.

### Delivery
- Delivery pipeline: the target runtime is not known. CI builds and tests the image, but does not publish it. Necessary later: image push to a registry (tag with version and commit), deployment manifests (for example Helm, with probes, resources and replicas), configuration and secrets per environment, and stages with promotion and the end-to-end test.
- Quality gates: CI runs only pre-commit and the tests. Missing: image vulnerability scan (for example Trivy), dependency audit (for example pip-audit), automated dependency updates (for example Renovate) and agentic reviews.

### Miscellaneous
- The initial titanic_overview notebook still has some heavy, unused dependencies (DuckDB, Pandas, ...). This was
  chosen at first due to familiarity and ease of use. It should be replaced with a lighter, more focused notebook that uses only the necessary dependencies for the analysis.

## Architecture Design Decisions (ADRs)
Can be found in [docs/adrs](./adrs). Due to scope of the project a simplified structure is used. For further explanation, refer to the [ADR skill](../.claude/skills/adr/SKILL.md).
