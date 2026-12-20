import pytest
from starlette.testclient import TestClient

from titanic_mcp.health import add_health_route


@pytest.mark.parametrize(
    ("healthy", "status_code"), [(True, 200), (False, 503)], ids=["healthy", "unhealthy"]
)
def test_health_status_code_follows_the_check_without_a_token(server, healthy, status_code):
    add_health_route(server, lambda: healthy)
    with TestClient(server.http_app(stateless_http=True)) as client:
        assert client.get("/health").status_code == status_code
