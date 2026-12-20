# 0001. Use a single query tool for the MCP interface

## Context and assumptions
AI agents from other teams use the MCP server to read data. We design the interface first (API first). The interface must stay stable while the data model grows.

- The data is analytical. The server is read-only.
- Agents need a small, safe and well-defined way to ask for numbers.
- New metrics must be easy to add later.
- The Titanic data set is only a demonstration. The interface must not depend on its size.

## Decision
We offer one query tool. It takes three structured inputs:

- `metrics`: the values to calculate
- `group_bys`: the dimensions to group by
- `filters`: the conditions on the data, in conjunctive normal form (CNF)

Example:

```json
{
  "metrics": ["survival_rate"],
  "group_bys": ["pclass"],
  "filters": [
    [{"dimension": "sex", "operator": "eq", "value": "female"}],
    [{"dimension": "age_group", "operator": "eq", "value": "adult"},
     {"dimension": "age_group", "operator": "eq", "value": "senior"}]
  ]
}
```

- The top-level list is an AND of clauses.
- Each clause is an OR of conditions.
- A condition has a dimension, an operator (for example `eq`, `neq`, `lt`, `gt`, `in`) and a value.

The server checks the whole input against the JSON schema in `api/input_schema.json`. It rejects unknown fields, metrics, dimensions and operators. The server builds queries only from validated input, with parameters. Agents never send SQL. Joins and other details of the data model stay inside the server.

Agents find the available metrics and dimensions in the tool schema. The schema lists them as enums. The field descriptions explain each value. This gives one source of truth: the list that validates the input is the list that agents read. We add a separate discovery tool only if the schema becomes too large. That change is compatible.

Rationale: one tool is easy to learn, to test and to extend. The defined lists limit what agents can ask. The server stays safe and predictable.

## Alternatives
- **Semantic layer (Apache Ossie, formerly OSI)**: expose a semantic layer. Not chosen. Ossie is a format to exchange semantic definitions, not a query interface. It is not at version 1.0 and has no Apache release yet. Its query interface is still a draft. It also offers many options that our server will not support.
- **One tool per endpoint**: build a dedicated tool for each question. Not chosen. It does not scale. Each new question needs a new tool, and agents must choose from a growing list.
- **Read-only text-to-SQL**: agents send SQL, or the server generates it from free text. Not chosen. The server cannot validate free-form queries against a defined set. This is not acceptable in a zero trust environment. Queries can be expensive or unsafe. Metrics can get different meanings in different queries. Such an interface is hard to test.
- **Existing SQLite MCP server**: use a generic server that gives agents raw SQL access. Not chosen.
  - Raw SQL is a security risk. Agents can run unsafe or expensive queries, and prompt injection can reach the database.
  - It has no domain logic abstraction. Each agent defines metrics and dimensions, for example `age_group`, in its own way.
  - It is not production ready. It has no authentication, no typed output, no observability and no tests.
- **MCP resource (or resource template)**: expose the query as a resource. Not chosen.
  - A resource has a URI. It cannot take complex structured input.
  - The application or the user controls resources. Agents must run the query on demand, so the model must control the call.
  - The server calculates metrics from validated input. This is a function call, not existing data.
  - Client support for resources is less consistent than for tools.

## Consequences
- Positive: small and stable interface. Adding a metric does not add a tool.
- Positive: the server validates all input. Free-form queries are not possible.
- Positive: agents get discovery without an extra tool call.
- Single source of truth: the JSON schema defines the interface. The server validates input with models generated from it ([ADR 0003](./0003-generate-pydantic-models-from-json-schema.md)). It publishes a tool schema built from these models. Tests make sure that this schema accepts the same input and has the same descriptions as the file. No second list of metrics or dimensions may exist in the code.
- Negative or risks: agents cannot ask for anything outside the defined metrics and dimensions. We maintain the definitions ourselves.
- Negative or risks: the tool schema grows with every metric and dimension.
- Negative or risks: every dimension can be unknown (`null`). The result of a filter for these rows is an edge case. For example, `sex neq "male"` may or may not return passengers with unknown sex. We must define this behavior and document it.
- Compatibility rule: we may only extend the schema, for example add metrics, dimensions, operators or optional fields. We never remove or change the meaning of existing parts. A breaking change needs a new ADR.
- Follow-up work: define the first metrics, dimensions and operators. Write the JSON schema. Review this decision when Ossie has a stable release.
- Follow-up work: Static content, for example a catalog of metrics and dimensions or the `null` filter behavior, can become a resource later. This is a compatible extension.
