from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from sqlalchemy import Engine, event

from titanic_mcp.models import Query, Row
from titanic_mcp.server import Handler

tracer = trace.get_tracer(__name__)


def configure_tracing(exporter: SpanExporter) -> TracerProvider:
    """FastMCP creates the tool spans. They stay no-ops until a provider like this one is set."""
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return provider


def traced_handler(handler: Handler) -> Handler:
    """Adds the query to the tool span and wraps the handler in a child span."""

    def handle(query: Query) -> list[Row]:
        # Only names, never filter values: spans must not contain input values (ADR 0008)
        trace.get_current_span().set_attributes(
            {
                "titanic_mcp.query.metrics": [m.root for m in query.metrics],
                "titanic_mcp.query.group_bys": [d.root for d in query.group_bys],
                "titanic_mcp.query.filter_dimensions": sorted(
                    {c.root.dimension for f in query.filters for c in f.root}
                ),
            }
        )
        with tracer.start_as_current_span("query engine"):
            return handler(query)

    return handle


def traced_engine(engine: Engine) -> Engine:
    """Adds the SQL text of each statement to the current span."""
    event.listen(engine, "before_cursor_execute", _record_sql_text)
    return engine


def _record_sql_text(conn, cursor, statement, parameters, context, executemany) -> None:
    # The statement has placeholders; the values are in parameters, which we do not record
    trace.get_current_span().set_attribute("db.query.text", statement)
