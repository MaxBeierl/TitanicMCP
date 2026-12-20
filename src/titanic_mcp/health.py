from collections.abc import Callable

from fastmcp import FastMCP
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

HealthCheck = Callable[[], bool]


def add_health_route(server: FastMCP, is_healthy: HealthCheck) -> None:
    """Adds GET /health for the probes of the platform. It needs no token, as probes have none."""

    @server.custom_route("/health", methods=["GET"])
    async def health(_: Request) -> JSONResponse:
        # The check blocks on the database, so it must not block the event loop
        if await run_in_threadpool(is_healthy):
            return JSONResponse({"status": "healthy"})
        return JSONResponse({"status": "unhealthy"}, status_code=503)
