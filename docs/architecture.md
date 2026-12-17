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
- for the first demo, a common laptop must be sufficient as a runtime
- a containerized, stateless application gives sufficient freedom for later production deployment; since the data never changes while the server runs, every instance can contain its own copy of the database and the server can scale horizontally (see open issue on the packaged SQLite database)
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
- TODO

## Solution Architecture
The server has one MCP tool, `query` (see [ADR 0001](./adrs/0001-use-single-query-tool-for-mcp-interface.md)). The JSON schema in [api/schema.json](../api/schema.json) defines the tool input. We define the API first and then implement it.

### Components
| Component | Responsibility |
|---|---|
| MCP layer | Exposes the `query` tool. Publishes the JSON schema as the tool schema. Handles transport, authentication and error responses. |
| Validator | Checks the tool input against the JSON schema. Rejects all invalid input before any query runs. |
| Query builder | Translates validated input into a parameterized SQL statement. Holds the SQL expression for each metric and dimension. Agents never send SQL. |
| Data access | Runs the statement on a read-only database connection. Applies the timeout and the row limit. Returns rows. |

Each component gets its dependencies through its constructor (dependency injection). Tests can then replace the database or the validator with a fake.

### Request flow
1. An agent calls `query` with `metrics`, `group_bys` and `filters`.
2. The MCP layer authenticates the caller.
3. The validator checks the input. On failure, the server returns a structured error and does not touch the database.
4. The query builder creates the SQL statement and its parameters.
5. Data access runs the statement and returns the rows.
6. The MCP layer returns the result to the agent.

### Deployment
- One container image. The application is stateless, so we can run several replicas.
- The database file is read-only. For the demo, the image contains it or a read-only volume provides it.
- The container writes logs to stdout. Metrics and traces use a standard, vendor-neutral format.
- CI runs the unit tests, the integration tests and the end-to-end tests, and builds the image.

### Single source of truth
The JSON schema holds the names of all metrics and dimensions. The query builder holds their meaning (the SQL). A test must check that both lists are equal, so that no second list can drift.

## Open issues

### To check
- Technology stack: MCP SDK, web framework, database access library. Needs an ADR.
- Transport: stdio or streamable HTTP. A zero trust deployment needs HTTP.
- Authentication and authorization mechanism. Needs an ADR.
- Observability stack for logs, metrics and traces. Needs an ADR.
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
Can be found in [docs/adrs](./adrs). Due to scope of the project a simplified structure is used.
- title, including number
- context & assumptions
- decision, including rationale
- alternatives
- consequences

Some common properties are omitted, including:
- Status: no other stakeholders beside me, short duration of project
