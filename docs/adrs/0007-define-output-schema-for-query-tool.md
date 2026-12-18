# 0007. Define an output schema for the query tool

## Context and assumptions
`api/schema.json` defines only the input of `query` ([ADR 0001](./0001-use-single-query-tool-for-mcp-interface.md)). The output is part of the same contract with the agents. Today the handler returns `{"rows": [...]}` with the type `dict[str, list[dict[str, Any]]]`. FastMCP publishes a loose output schema from this type. It gives no column names and no types.

- We define the API first, then implement it.
- Agents must know the type of each value, for example that `survival_rate` is a number between 0 and 1.

## Decision
We define the output of `query` in a separate JSON schema file, `api/output_schema.json`.

- The result is an object with `rows`. Each row is an object. Its keys are the requested dimensions and metrics. This is the current shape.
- The row schema lists every metric and dimension as an optional property, with its type and description. It rejects unknown properties.
- We generate a Pydantic model from the file, as for the input ([ADR 0003](./0003-generate-pydantic-models-from-json-schema.md)). The tool returns this model. FastMCP publishes the schema as the tool `outputSchema`. The model validates the result when the tool builds it.

Rationale:
- Stable contract: the output gets the same API-first treatment and compatibility rule as the input (ADR 0001).
- Typed values: agents and tests know the type of each column.
- Testable contract: tests check results against the schema, like the input cases.
- use the `{"rows": [{...}]}` shape: it is easy to iterate over rows and columns, and can be easily extended with
  metadata in the future (e.g. for pagination).

## Alternatives
- **No output schema**: keep the loose dict. Not chosen. Agents get no types, and we cannot test the contract.
- **Columns and rows as lists**: `{"columns": [...], "rows": [[...]]}`. Smaller, but agents must map positions to names. Not chosen.
- **Hand-written return model in code, no JSON file**: Not chosen. The contract would live only in code, against the API-first approach.

## Consequences
- Follow-up work: rename `api/schema.json` to `api/input_schema.json` for symmetry with the output schema.
- Positive: agents see the result structure and the types before the first call.
- Positive: the model rejects a result that does not match the schema, so a bug in the query builder cannot silently change the contract.
- Negative: rows as objects repeat the column names in each row. This makes large results larger. It is acceptable for the current data size (see pagination in `docs/architecture.md`).
- Risk: the names of metrics and dimensions now exist in two files. They can drift. Mitigation: a test checks that the row properties in `api/output_schema.json` equal the metric and dimension enums in `api/input_schema.json`.
- Risk: a key that the caller did not request can appear in a row, because all properties are optional. Mitigation: a test checks that each row has exactly the requested metrics and group-bys.
- Follow-up work: extend the `datamodel-codegen` setup to generate from two files (one configuration takes one input today). Update the drift check.
- Follow-up work: define the type of each metric and dimension, including `null` for unknown values (open issue in `docs/architecture.md`).
- Follow-up work: add test data for valid and invalid outputs.
