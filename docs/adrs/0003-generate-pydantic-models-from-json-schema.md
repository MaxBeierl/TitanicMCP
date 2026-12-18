# 0003. Generate Pydantic models from the JSON schema

## Context and assumptions
[ADR 0001](./0001-use-single-query-tool-for-mcp-interface.md) makes `api/input_schema.json` the single source of truth for the tool input. The server must validate input against it. The query builder needs typed access to the validated values. The domain logic is small: it maps input to SQL.

## Decision
We generate Pydantic models from `api/input_schema.json` with `datamodel-code-generator`. The models validate the input and give typed access to it.

The schema uses only constructs that Pydantic can express:
- Explicit variants per dimension and operator group (for example `pclass_equality`, `pclass_membership`, `age_comparison`), not `if`/`then`/`else`.
- No `uniqueItems`. Pydantic cannot reject duplicates. The schema accepts them, and the query builder ignores them.
- The meaning of each metric and dimension is in the field description. Pydantic cannot keep a description per enum value.

Build step:
- `uv run datamodel-codegen` generates the package `src/titanic_mcp/models/`. The settings are in `pyproject.toml`.
- We commit the generated file. Reviewers see every API change in the diff.
- A pre-commit hook and a CI job run `datamodel-codegen --check`. They fail if the committed file differs from the generator output.
- The generator is a pinned development dependency. Ruff and Pyrefly skip the generated file.

Rationale: one validation step, typed values and no manual copy of the schema. FastMCP can use the models directly ([ADR 0002](./0002-use-fastmcp-as-mcp-layer.md)).

## Alternatives
- **`jsonschema` validates, the models only give typed access**: keeps every construct of JSON Schema. Not chosen. It needs two validation steps, the condition `value` gets the type `Any`, and nothing forces the validation to run first. This was our first version.
- **Hand-written DTOs**: decouple the API from the business logic. Not chosen. This helps when the domain logic is heavy and should not be coupled to the API. Here it only duplicates the schema and adds maintenance work.
- **Generate at build time, do not commit**: smaller diffs. Not chosen. Every build and IDE needs the generator, and reviewers do not see API changes.

## Consequences
- Positive: one validation step. All values are typed. Invalid input never reaches our code.
- Negative: the schema must stay within what Pydantic can express. The variants make it longer.
- Risk: a later schema change uses a construct that the generator drops without a warning. Mitigation: the models and the published schema run against all cases in `tests/data/input_schema` ([test_models.py](../../tests/titanic_mcp/test_models.py), [test_published_schema.py](../../tests/titanic_mcp/test_published_schema.py)). Every new rule needs a new invalid case.
- Risk: every schema change needs a new generation. Run `uv run datamodel-codegen` and commit the schema and the models together. Mitigated: the CI check fails otherwise.
- Follow-up work: the query builder must ignore duplicate metrics, dimensions and values.
