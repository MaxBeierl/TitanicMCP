from collections.abc import Callable
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.server.auth import TokenVerifier

from titanic_mcp.models import Dimension, Filter, Metric, Query, QueryResult, Row

Handler = Callable[[Query], list[Row]]

# The generated field definitions carry descriptions, constraints and defaults, so they exist once
FIELDS = Query.model_fields


def create_server(handler: Handler, auth: TokenVerifier) -> FastMCP:
    # mask_error_details: unexpected errors can contain sensitive information
    #   validation errors still reach the caller
    server = FastMCP("titanic-mcp", auth=auth, mask_error_details=True)

    @server.tool(description=(Query.__doc__ or "").strip())
    def query(
        metrics: Annotated[list[Metric], FIELDS["metrics"]],
        group_bys: Annotated[list[Dimension], FIELDS["group_bys"]],
        filters: Annotated[list[Filter], FIELDS["filters"]],
    ) -> QueryResult:
        return QueryResult(
            rows=handler(Query(metrics=metrics, group_bys=group_bys, filters=filters))
        )

    return server
