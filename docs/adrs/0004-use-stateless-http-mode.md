# 0004. Use stateless HTTP mode

## Context and assumptions
The server uses the streamable HTTP transport. This transport has two modes:

- **Stateful**: the server creates a session at the initialize handshake. The client sends the session ID with each request. The server can send its own messages to the client (sampling, elicitation, notifications).
- **Stateless**: the server keeps no session. Each request stands alone.

The server has one read-only tool, `query` (see [ADR 0001](./0001-use-single-query-tool-for-mcp-interface.md)). A call is one request and one response. The server never needs to call the client. We want to run several replicas of one container (see `docs/architecture.md`).

## Decision
We run FastMCP in stateless HTTP mode (`stateless_http=True`).

Rationale: we need no feature that requires a session. Any replica can answer any request. We need no sticky sessions and no shared session store.

## Alternatives
- **Stateful mode** (FastMCP default): supports server-to-client messages and resumable streams. Not chosen. We need none of these features. Sessions would force sticky routing or a shared session store when we run several replicas.

## Consequences
- Positive: replicas share no state. A restart or a scale-out does not break clients.
- Positive: a tool call works without an initialize handshake ([test](../../tests/titanic_mcp/test_tool_call.py), `test_tool_call_without_initialize_is_answered_in_stateless_mode`).
- Negative: the server cannot send requests or notifications to the client. Examples are progress updates, sampling and elicitation.
- Risk: a later feature may need a session, for example progress reports for long queries. Mitigation: a new ADR then replaces this one. The change is small, because the tool logic does not depend on the mode.
