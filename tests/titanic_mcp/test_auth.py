import logging

from fastmcp.server.auth import AccessToken, TokenVerifier

from titanic_mcp.auth import AllowAllVerifier
from titanic_mcp.server import create_server


class RejectAllVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        return None


def test_request_without_token_is_unauthorized(server, post_mcp, initialize_request):
    assert post_mcp(server, initialize_request) == 401


def test_request_with_rejected_token_is_unauthorized(handler, post_mcp, initialize_request):
    server = create_server(handler, RejectAllVerifier())
    assert post_mcp(server, initialize_request, {"Authorization": "Bearer any"}) == 401


def test_request_with_any_token_is_accepted_by_dummy_verifier(server, post_mcp, initialize_request):
    assert post_mcp(server, initialize_request, {"Authorization": "Bearer any"}) == 200


def test_dummy_verifier_warns_at_start_up(caplog):
    with caplog.at_level(logging.WARNING):
        AllowAllVerifier()
    assert "dummy" in caplog.text
