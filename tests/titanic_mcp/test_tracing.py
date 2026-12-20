import pytest
from fastmcp import Client
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind

from titanic_mcp.auth import AllowAllVerifier
from titanic_mcp.query_engine import create_default_query_engine
from titanic_mcp.server import create_server
from titanic_mcp.tracing import configure_tracing, traced_handler

# Values that must not get into a span
PRIVATE_AGE = 61.5
PRIVATE_TOWN = "Cherbourg"


@pytest.fixture(scope="module")
def span_exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


@pytest.fixture(scope="module")
def tracer_provider(span_exporter):
    return configure_tracing(span_exporter)


@pytest.fixture
def finished_spans(span_exporter, tracer_provider):
    """Gives the spans of the current test only."""
    span_exporter.clear()

    def finished_spans():
        tracer_provider.force_flush()
        return span_exporter.get_finished_spans()

    return finished_spans


@pytest.fixture
def traced_server(handler):
    return create_server(traced_handler(handler), AllowAllVerifier())


@pytest.fixture
def real_server():
    return create_server(traced_handler(create_default_query_engine()), AllowAllVerifier())


def _tool_span(spans):
    # The in-memory client creates a client span with the same name
    (span,) = [s for s in spans if s.name == "tools/call query" and s.kind == SpanKind.SERVER]
    return span


@pytest.mark.anyio
async def test_tool_call_span_contains_the_query_names_only(traced_server, finished_spans):
    arguments = {
        "metrics": ["survival_rate", "average_fare"],
        "group_bys": ["pclass"],
        "filters": [
            [{"dimension": "age", "operator": "gte", "value": PRIVATE_AGE}],
            [{"dimension": "embarked", "operator": "eq", "value": PRIVATE_TOWN}],
        ],
    }
    async with Client(traced_server) as client:
        await client.call_tool("query", arguments)

    attributes = _tool_span(finished_spans()).attributes
    assert attributes["titanic_mcp.query.metrics"] == ("survival_rate", "average_fare")
    assert attributes["titanic_mcp.query.group_bys"] == ("pclass",)
    assert attributes["titanic_mcp.query.filter_dimensions"] == ("age", "embarked")
    assert PRIVATE_TOWN not in str(attributes)
    assert str(PRIVATE_AGE) not in str(attributes)


def test_tool_call_span_contains_the_authenticated_caller(
    server, post_mcp, tool_call_request, finished_spans
):
    post_mcp(server, tool_call_request, {"Authorization": "Bearer any"})
    assert _tool_span(finished_spans()).attributes.get("enduser.id") == "anonymous"


@pytest.mark.anyio
async def test_query_engine_span_is_a_child_of_the_tool_span_and_its_sql_has_no_values(
    real_server, finished_spans
):
    arguments = {
        "metrics": ["passenger_count"],
        "filters": [
            [{"dimension": "age", "operator": "gte", "value": PRIVATE_AGE}],
            [{"dimension": "embarked", "operator": "eq", "value": PRIVATE_TOWN}],
        ],
    }
    async with Client(real_server) as client:
        await client.call_tool("query", arguments)

    spans = finished_spans()
    tool_span = _tool_span(spans)
    (engine_span,) = [span for span in spans if span.name == "query engine"]
    assert engine_span.parent.span_id == tool_span.context.span_id
    statement = engine_span.attributes["db.query.text"]
    assert PRIVATE_TOWN not in statement
    assert str(PRIVATE_AGE) not in statement
