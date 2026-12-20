# 0009. Use dummy authentication for the first version

## Context and assumptions
`docs/architecture.md` says the server runs in a zero trust environment. Authentication is a production requirement. The project has a short time budget. A real setup needs an identity provider, which does not exist for the demo.

- There is no row-level security. Everyone who can authenticate may read all data.
- Authentication is therefore the only access control.

## Decision
We build all authentication code now. The verifier is a dummy that accepts every request.

- The MCP layer takes a token verifier through its constructor (dependency injection). FastMCP defines the verifier interface ([ADR 0002](./0002-use-fastmcp-as-mcp-layer.md)).
- The first implementation is `AllowAllVerifier`. It always returns a valid result.
- The server writes a warning to the log at start-up when it uses this verifier.
- A real verifier replaces it later through configuration, for example FastMCP's `JWTVerifier` with the issuer and audience of the identity provider. No other code changes.
- Tests cover the full path. They use a fake verifier that rejects requests, so that the rejection path is tested.

Rationale: the structure and the tests exist from the start, so real authentication is a change of one component. The demo needs no identity provider.

## Alternatives
- **No authentication code**: less work now. Not chosen. Adding authentication later changes the request flow and the tests.
- **Real JWT verification now**: matches the zero trust assumption. Not chosen. It needs an identity provider and key management, which the demo does not have.
- **Static API key**: simple. Not chosen. It does not identify callers and has no standard way to rotate keys.

## Consequences
- Positive: the request flow is final. The rejection path is tested.
- Negative or risks: the server has no access control. It must not run in a shared or production environment with the dummy verifier. The start-up warning and the documentation state this.
- Follow-up work: write an ADR for the real mechanism (identity provider, token format, scopes) before production use.
- Follow-up work: add the authenticated caller to the trace spans ([ADR 0008](./0008-use-opentelemetry-traces-for-observability.md)).
