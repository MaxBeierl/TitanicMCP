import pytest
from fastmcp import Client

from titanic_mcp.models import Query


@pytest.mark.anyio
async def test_handler_receives_the_arguments_as_typed_query(server, handler, arguments):
    async with Client(server) as client:
        await client.call_tool("query", arguments)
    handler.assert_called_once_with(Query.model_validate(arguments))


@pytest.mark.anyio
async def test_handler_rows_are_returned_as_structured_content(server, arguments, rows):
    async with Client(server) as client:
        result = await client.call_tool("query", arguments)
    assert result.structured_content == {"rows": rows}


@pytest.mark.anyio
async def test_invalid_input_does_not_reach_the_handler(server, handler, invalid_input):
    async with Client(server) as client:
        await client.call_tool("query", invalid_input, raise_on_error=False)
    handler.assert_not_called()


@pytest.mark.anyio
async def test_invalid_arguments_return_a_tool_error(server):
    async with Client(server) as client:
        result = await client.call_tool("query", {"metrics": ["unknown"]}, raise_on_error=False)
    assert result.is_error


def test_tool_call_without_initialize_is_answered_in_stateless_mode(
    server, post_mcp, tool_call_request
):
    assert post_mcp(server, tool_call_request, {"Authorization": "Bearer any"}) == 200


@pytest.mark.anyio
async def test_handler_rows_outside_the_output_schema_return_a_tool_error(
    server, handler, arguments
):
    handler.return_value = [{"deck": "A"}]
    async with Client(server) as client:
        result = await client.call_tool("query", arguments, raise_on_error=False)
    assert result.is_error


# potentially flaky test
@pytest.mark.anyio
async def test_unexpected_handler_error_details_do_not_reach_the_agent(server, handler, arguments):
    handler.side_effect = RuntimeError("no such table: Observation")
    async with Client(server) as client:
        result = await client.call_tool("query", arguments, raise_on_error=False)
    assert "Observation" not in str(result.content)
