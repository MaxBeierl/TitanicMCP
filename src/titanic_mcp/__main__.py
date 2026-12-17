from typing import Any

from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

from titanic_mcp.auth import AllowAllVerifier
from titanic_mcp.models import Query
from titanic_mcp.server import create_server
from titanic_mcp.tracing import configure_tracing


def handler(query: Query) -> list[dict[str, Any]]:
    raise NotImplementedError("the query logic is not implemented yet")


def main() -> None:
    # The exporter reads its endpoint and headers from the OTEL_EXPORTER_OTLP_* variables
    configure_tracing(OTLPSpanExporter())
    server = create_server(handler, AllowAllVerifier())
    # Host and port come from FASTMCP_HOST and FASTMCP_PORT; replicas share no session state
    server.run(transport="http", stateless_http=True)


if __name__ == "__main__":
    main()
