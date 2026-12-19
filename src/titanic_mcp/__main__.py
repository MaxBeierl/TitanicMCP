from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

from titanic_mcp.auth import AllowAllVerifier
from titanic_mcp.query_engine import create_default_query_engine
from titanic_mcp.server import create_server
from titanic_mcp.tracing import configure_tracing


def main() -> None:
    # The exporter reads its endpoint and headers from the OTEL_EXPORTER_OTLP_* variables
    configure_tracing(OTLPSpanExporter())
    server = create_server(create_default_query_engine(), AllowAllVerifier())
    # Host and port come from FASTMCP_HOST and FASTMCP_PORT; replicas share no session state
    server.run(transport="http", stateless_http=True)


if __name__ == "__main__":
    main()
