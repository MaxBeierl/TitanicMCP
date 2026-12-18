import pytest
from fastmcp import Client
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from titanic_mcp.tracing import configure_tracing


@pytest.fixture(scope="module")
def span_exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


@pytest.fixture(scope="module")
def tracer_provider(span_exporter):
    return configure_tracing(span_exporter)


@pytest.mark.anyio
async def test_tool_call_creates_a_span(server, arguments, span_exporter, tracer_provider):
    async with Client(server) as client:
        await client.call_tool("query", arguments)
    tracer_provider.force_flush()
    assert "tools/call query" in [span.name for span in span_exporter.get_finished_spans()]


def test_tool_call_span_contains_the_authenticated_caller(
    server, post_mcp, tool_call_request, span_exporter, tracer_provider
):
    post_mcp(server, tool_call_request, {"Authorization": "Bearer any"})
    tracer_provider.force_flush()
    callers = {
        span.attributes.get("enduser.id")
        for span in span_exporter.get_finished_spans()
        if span.name == "tools/call query"
    }
    assert "anonymous" in callers
