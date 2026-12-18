# 0002. Use FastMCP as the MCP layer

## Context and assumptions
The server needs an MCP framework for the Python language. It must support the production requirements in `docs/architecture.md`: authentication, horizontal scaling and tracing. Agents from other teams call the server over HTTP. The server has one tool for now (see [ADR 0001](./0001-use-single-query-tool-for-mcp-interface.md)).

We implement no write operations now. We want to keep the option open. If we add writes, we would build them as a classical REST API. Then we could wrap that API as MCP tools.

## Decision
We use FastMCP (standalone package) as the MCP layer.

### Rationale:
- It is widely used and simple. A tool is a decorated function.
- It has built-in authentication for HTTP transports: token verifiers (`JWTVerifier`) and OAuth providers. We can replace the dummy verifier of [ADR 0009](./0009-use-dummy-authentication-for-the-first-version.md) without a design change.
- It emits OpenTelemetry spans for tool calls. See [ADR 0008](./0008-use-opentelemetry-traces-for-observability.md).
- It can wrap a FastAPI app or an OpenAPI spec as tools (`FastMCP.from_fastapi`). It also accepts hand-written tools
  in the same server. This keeps the REST option open (even if not needed for now).
- The decision is not critical. The query logic (validator, query builder, data access) does not depend on the MCP layer. Only a thin adapter calls it. We can replace the framework, or add a REST layer, without changing the logic.

## Alternatives
- **Official MCP Python SDK**: the reference library, with fewer moving parts. Not chosen. We would write more ourselves for authentication and middleware, and we found no feature to wrap REST endpoints. Its API changed in v2 (`FastMCP` became `MCPServer`). We did not check its authentication and tracing support in detail.
- **FastAPI-MCP**: exposes FastAPI endpoints as MCP tools, with authentication through FastAPI dependencies. Not chosen. We have no REST API now, and it is not meant for hand-written tools. FastMCP gives the same wrapping feature.

## Consequences
- Positive: authentication, tracing and a path to REST wrapping are available when we need them.
- Positive: stateless HTTP mode works. A tool call needs no session, so any replica can answer it ([test](../../tests/titanic_mcp/test_tool_call.py), `test_tool_call_without_initialize_is_answered_in_stateless_mode`).
- Positive: we use the standard, documented decorator tool with the generated models ([ADR 0003](./0003-generate-pydantic-models-from-json-schema.md)). FastMCP validates the arguments and returns a tool error for invalid input. Our handler gets a typed `Query` ([test](../../tests/titanic_mcp/test_tool_call.py)). The parameters reuse the generated field definitions, so descriptions, constraints and defaults exist only once ([`server.py`](../../src/titanic_mcp/server.py)):

  ```python
  @server.tool(description=(Query.__doc__ or "").strip())
  def query(
      metrics: Annotated[list[Metric], FIELDS["metrics"]],
      group_bys: Annotated[list[Dimension], FIELDS["group_bys"]],
      filters: Annotated[list[Filter], FIELDS["filters"]],
  ) -> dict[str, list[dict[str, Any]]]:
      return {"rows": handler(Query(metrics=metrics, group_bys=group_bys, filters=filters))}
  ```

- Positive: agents discover the API through the published schema (ADR 0001). FastMCP builds it from the models and replaces `$ref` with the referenced definitions (`dereference_schemas=True`, the default), because many clients do not resolve `$ref`. The published schema therefore differs in form from `api/input_schema.json`. The [test](../../tests/titanic_mcp/test_published_schema.py) checks that it accepts and rejects the same cases and has the same descriptions.
- Negative: the function signature repeats the names of the top-level fields. Mitigation: a new or renamed field in the schema fails the description test above.
- Risk: wrapping REST endpoints creates one tool per endpoint, which [ADR 0001](./0001-use-single-query-tool-for-mcp-interface.md) rejected. The FastMCP documentation also advises against mirroring a REST API to agents. Mitigation: wrapping needs its own ADR, and we select the endpoints explicitly.
