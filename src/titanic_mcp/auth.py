import logging

from fastmcp.server.auth import AccessToken, TokenVerifier

logger = logging.getLogger(__name__)


class AllowAllVerifier(TokenVerifier):
    """Dummy for the first version (ADR 0009). A real verifier must replace it before production."""

    def __init__(self) -> None:
        super().__init__()
        logger.warning("Authentication is a dummy: every bearer token is accepted")

    async def verify_token(self, token: str) -> AccessToken | None:
        return AccessToken(token=token, client_id="anonymous", scopes=[])
