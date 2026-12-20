import os

from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

from titanic_mcp.auth import AllowAllVerifier
from titanic_mcp.health import add_health_route
from titanic_mcp.query_engine import DATABASE, create_default_query_engine
from titanic_mcp.server import create_server
from titanic_mcp.tracing import configure_tracing, traced_handler


def main() -> None:
    if os.environ.get("OTEL_TRACES_EXPORTER") == "otlp":
        # The exporter reads its endpoint and headers from the OTEL_EXPORTER_OTLP_* variables
        configure_tracing(OTLPSpanExporter())

    query_engine = create_default_query_engine(os.environ.get("TITANIC_MCP_DATABASE", DATABASE))
    server = create_server(traced_handler(query_engine), AllowAllVerifier())
    add_health_route(server, query_engine.is_healthy)

    # show_banner: avoid call to pypi.org by disabling banner
    server.run(transport="http", stateless_http=True, show_banner=False)


if __name__ == "__main__":
    main()
