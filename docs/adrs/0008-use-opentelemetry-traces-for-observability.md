# 0008. Use OpenTelemetry traces for observability

## Context and assumptions
`docs/architecture.md` requires logging, metrics and tracing. We deploy as containers that scale horizontally. The team has not chosen an observability backend yet.

## Decision
We add distributed traces with OpenTelemetry (OTel). We do this first. Logs and metrics follow later.

- Server and query engine use the OTel API only. The API does nothing until an SDK and an exporter are configured. Local runs and tests therefore need no setup.
- The entry point configures the SDK with the OTLP exporter when `OTEL_TRACES_EXPORTER=otlp`. The exporter reads the other standard `OTEL_*` environment variables (for example `OTEL_EXPORTER_OTLP_ENDPOINT`). The code contains no vendor names.
- FastMCP creates a span for each tool call ([ADR 0002](./0002-use-fastmcp-as-mcp-layer.md)). It contains the authenticated caller as `enduser.id`.
- Tracing code stays out of the control flow. `titanic_mcp.tracing` wraps instances where they are built. Server and query engine contain no tracing code.
  - `traced_handler` adds the names of the requested metrics, group-by dimensions and filter dimensions to the tool span. It wraps the handler in the child span `query engine`. The entry point applies it.
  - `traced_engine` adds a SQLAlchemy event listener to one engine. The listener adds the SQL text with placeholders to the current span as `db.query.text`. `create_default_query_engine` applies it.
- Validation and query building get no separate spans. They run in-process and take microseconds, so their spans would add noise but no information.
- Spans must not contain input values or result rows. Our attributes contain only names and SQL text with placeholders. For an exception, see the consequences.

Rationale: OTel is the vendor-neutral standard. Any backend can receive OTLP data.

## Alternatives
- **No tracing, only logs**: simplest. Not chosen. Logs from several replicas do not show where time goes in one request.
- **A vendor SDK**: tight integration with one product. Not chosen. It locks us in before we know the backend.
- **The OTel SQLAlchemy instrumentation package** for the database span: no own code. Not chosen. `instrument()` patches SQLAlchemy globally and needs `greenlet` for its asyncio support, which we do not use. It instruments only once per process, so a call for a second engine does nothing. Two small wrappers fit the dependency injection.

## Consequences
- Positive: no backend decision now. We see where time goes inside a request.
- Positive: `scripts/demo.sh` shows the traces locally in Jaeger.
- Negative or risks: tracing alone does not give alerts. Metrics and structured logs still need decisions. They stay open in `docs/architecture.md`.
- Negative or risks: the `query engine` span records the SQL text. Statements contain placeholders, not values. A test checks this.
- Negative or risks: when validation fails, the handler does not run. The tool span then has no query attributes and no child span. FastMCP writes the validation error to the span status and to an `exception` event. The error message contains the invalid input value. We accept this: only invalid input is affected, and the input contains only categories and ages, not personal data. If the input gets sensitive fields, we redact these spans, for example with a wrapper around the exporter.
- Negative or risks: our own spans do not follow every OTel database convention, for example connection details. We add them when a backend needs them.
