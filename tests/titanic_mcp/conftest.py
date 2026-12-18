from unittest.mock import Mock

import pytest
from fastmcp import Client, FastMCP
from starlette.testclient import TestClient

from titanic_mcp.auth import AllowAllVerifier
from titanic_mcp.server import create_server

MCP_HEADERS = {"Accept": "application/json, text/event-stream"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def arguments() -> dict:
    return {
        "metrics": ["passenger_count"],
        "filters": [[{"dimension": "sex", "operator": "in", "value": ["male"]}]],
    }


@pytest.fixture
def rows() -> list[dict]:
    return [{"passenger_count": 1}]


@pytest.fixture
def handler(rows) -> Mock:
    return Mock(return_value=rows)


@pytest.fixture
def server(handler) -> FastMCP:
    return create_server(handler, AllowAllVerifier())


@pytest.fixture
async def published_tool(server):
    async with Client(server) as client:
        (tool,) = await client.list_tools()
    return tool


@pytest.fixture
def initialize_request() -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "0"},
        },
    }


@pytest.fixture
def tool_call_request(arguments) -> dict:
    return {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": "query", "arguments": arguments},
    }


@pytest.fixture
def post_mcp():
    """Posts a JSON-RPC request to the HTTP app and returns the status code."""

    def post(server: FastMCP, body: dict, headers: dict | None = None) -> int:
        with TestClient(server.http_app(stateless_http=True)) as client:
            return client.post("/mcp", json=body, headers=MCP_HEADERS | (headers or {})).status_code

    return post
