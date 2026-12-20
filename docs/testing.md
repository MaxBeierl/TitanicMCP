# Testing strategy
CI builds the runtime image and runs the end-to-end test on it. It then builds the `ci` image (the same base plus the dev tools), pushes it to the GitHub container registry, and runs all pre-commit hooks (lint, format, type check, lockfile, generated models) and all tests in it. The tests run in the process, without a network; only the end-to-end test starts a container. `create_server` gets its handler and its token verifier as parameters, so tests replace them with a mock or a fake.

## API tests
The API is the contract with the agents. One shared set of test data checks every form of it.

- Test data: [tests/data/input_schema](../tests/data/input_schema) (input) and [tests/data/output_schema](../tests/data/output_schema) (output) have one JSON file per case, in `valid/` and `invalid/`. The file name says what the case checks, for example `embarked_code_instead_of_town.json`. Every new rule in a schema needs a new invalid case. `tests/conftest.py` gives the cases of one schema to the tests as the parameters `valid_input`, `invalid_input`, `valid_output` and `invalid_output`. Tests that are the same for both schemas use `valid_case` and `invalid_case`; these give the schema name and the case.
- JSON Schema compliance ([test_schema.py](../tests/test_schema.py)): both files in `api/` are valid JSON Schemas (draft 2020-12). Each accepts its valid cases and rejects its invalid cases. The output row columns and dimension values equal those of the input schema.
- Pydantic models ([test_models.py](../tests/titanic_mcp/test_models.py)): the generated input and output models accept and reject the same cases. This shows that the generator kept every rule of the schema.
- Published schema ([test_published_schema.py](../tests/titanic_mcp/test_published_schema.py)): the input and output schemas that FastMCP publishes accept and reject the same cases.
- Descriptions for tool discovery ([test_published_descriptions.py](../tests/titanic_mcp/test_published_descriptions.py)): discoverability is part of the contract, and this test covers it. Agents pick and fill the tool by its descriptions, and read the result by the descriptions of its columns. The published tool description and the field descriptions must equal those in `api/input_schema.json`. The published result description and the column descriptions must equal those in `api/output_schema.json`. A test also fails when a top-level field is added or renamed in a schema, but not in the tool. When you add a field or a column, give it a description and keep this test green.

## Server tests
These tests use the real server from `create_server`. The FastMCP in-memory client tests the MCP protocol. The Starlette test client sends HTTP requests to the app, because the in-memory client skips authentication.

- Tool call ([test_tool_call.py](../tests/titanic_mcp/test_tool_call.py)): the handler gets a typed `Query` and its rows come back as structured content, without columns that the caller did not request. A row outside the output schema gives a tool error. The agent does not see the details of an unexpected error. No invalid case reaches the handler, and the agent gets a tool error. A tool call without a session works (stateless HTTP).
- Authentication ([test_auth.py](../tests/titanic_mcp/test_auth.py)): a request without a token or with a rejected token gets HTTP 401. The dummy verifier accepts any token and writes a warning at start-up.
- Health ([test_health.py](../tests/titanic_mcp/test_health.py)): `GET /health` needs no token and gives 200 or 503, as the check says.
- Tracing ([test_tracing.py](../tests/titanic_mcp/test_tracing.py)): a tool call creates the span `tools/call query`. The span contains the authenticated caller as `enduser.id`; FastMCP sets it. It also contains the names of the metrics, group-by dimensions and filter dimensions, but no filter values. With the real query engine, the span `query engine` is a child of the tool span; its SQL text contains no filter values. The tests wrap the handler with `traced_handler`, as the entry point does. The test collects spans with an in-memory exporter.

## Query engine tests
The tests are in [tests/titanic_mcp/query_engine](../tests/titanic_mcp/query_engine).

- Mappers: the tests read every metric, every dimension and every combination of condition variant, operator and value from the generated models. An extension of the API thus extends the tests, and a value type without test values fails the test. Separate tests check how null values are matched.
- SQL statements ([test_mapper.py](../tests/titanic_mcp/query_engine/test_mapper.py)): for each valid input in `tests/data/input_schema/valid`, [tests/data/sql_expressions](../tests/data/sql_expressions) has the expected SQL in a file with the same name. The test renders generic ANSI SQL and ignores layout differences.
- Integration ([test_engine.py](../tests/titanic_mcp/query_engine/test_engine.py)): for each valid input, [tests/data/expected_output](../tests/data/expected_output) has the expected result in a file with the same name. The test parses input and output as models and runs the query against `data/titanic.db`. It ignores the row order. The expected numbers have 6 decimals, so it compares numbers with a tolerance of 1e-6. For a new case, check the expected output independently, for example against the [notebook](../adhoc_analysis/titanic_overview.ipynb); do not copy the output of the engine. Further tests check known counts for the metrics and the unknown values. The engine of the default query engine cannot write to the database. The query engine is healthy with the database and unhealthy without it.

## Tests per step (to discuss)
The table maps the steps of the [request flow](architecture.md#request-flow) to the tests that check them.

| Step | Transformation | Tests                                                                                                                                                   |
|---|---|---------------------------------------------------------------------------------------------------------------------------------------------------------|
| 1 | The agent builds the request | API tests: published schema and descriptions. End-to-end test: tool list. The agent itself is not tested.                                               |
| 2 | Authentication | Server test: `test_auth.py`. End-to-end test: request without a token.                                                                                  |
| 3 | JSON to `Query` | API tests: `test_schema.py`, `test_models.py`, `test_published_schema.py`. Server test: `test_tool_call.py` (invalid input does not reach the handler). |
| 4 | `Query` to `Select` | Unit tests: `test_metrics.py`, `test_dimensions.py`, `test_filters.py`, `test_mapper.py` (expected SQL).                                                |
| 5 | `Select` to `list[Row]` | Integration test: `test_engine.py` on `data/titanic.db`.                                                                                                |
| 6 | `list[Row]` to the response | API tests: output cases of `test_models.py`, `test_published_descriptions.py`. Server test: `test_tool_call.py`.                                        |
| 1 to 6 | All steps | End-to-end test.                                                                                                                                        |

To discuss:
- Step 1 has only indirect tests. A test with a real agent could show if the descriptions are sufficient to pick and fill the tool.
- Steps 2 and 3 run inside FastMCP. Our tests check its behaviour through the public interface, not its code.

## End-to-end test
[scripts/e2e.sh](../scripts/e2e.sh) starts the runtime image and calls it over HTTP: the health check, a request without a token (401), the tool list with the documentation of the tool, and a tool call for each valid test input of the input schema, compared with its expected output (new files apply at once). This covers the image and the wiring in `__main__.py`. CI runs it after it builds the runtime image.

## Review of the test cases
[adhoc_analysis/test_case_review.ipynb](../adhoc_analysis/test_case_review.ipynb) helps a human to review the query test cases. For each valid input, it shows the input and the expected output, prints the expected SQL and runs it on the database with `sqlite3`, without the server. The input and the expected output in the notebook are copies: when a case changes or a new case is added, update the notebook too.
