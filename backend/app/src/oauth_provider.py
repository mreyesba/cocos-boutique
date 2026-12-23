"""OAuth 2.1 authorization server for the MCP endpoint.

The flow, as an MCP client (e.g. Claude) sees it:

 1. Calls /mcp with no token        -> 401 + WWW-Authenticate pointing at
                                       /.well-known/oauth-protected-resource/mcp
 2. Reads that, then                 /.well-known/oauth-authorization-server
 3. Registers itself                 POST /register        (dynamic client registration)
 4. Sends the user's browser to      GET  /authorize       (with PKCE code_challenge)
      -> authorize() below parks the request and redirects to the React login page
         FRONTEND_URL/oauth2.0/mcp?request_id=...
 5. User logs in there               POST /api/oauth/mcp/approve   (routes/oauth.py)
      -> complete_authorization() issues a one-time code and the page redirects
         the browser back to the client's redirect_uri with ?code=...&state=...
 6. Client swaps the code            POST /token          (PKCE checked by the SDK)
      -> exchange_authorization_code() returns our MCP-purpose JWT + refresh token
 7. Calls /mcp with                  Authorization: Bearer <jwt>
      -> load_access_token() verifies it on every request

Steps 1-4 and 6 are routes FastMCP/the MCP SDK provide; this class fills in what
is specific to Cocos: our login page, our scopes and our JWTs. (Same design as
mediplat's provider, without roles.)

Storage is in memory (inherited from InMemoryOAuthProvider): registered clients,
pending requests, codes and refresh tokens are lost on restart, and it only works
with a single backend process. Access tokens are stateless JWTs, so they keep
working across restarts until they expire.
"""

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from fastmcp.server.auth.auth import ClientRegistrationOptions, RevocationOptions
from fastmcp.server.auth.providers.in_memory import InMemoryOAuthProvider
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    RefreshToken,
    TokenError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken

from security import (
    MCP_SCOPES,
    TokenPurpose,
    create_access_token,
    decode_access_token,
    scopes_for,
)

PENDING_REQUEST_EXPIRY_SECONDS = 10 * 60   # time the user has to log in
AUTH_CODE_EXPIRY_SECONDS = 5 * 60
ACCESS_TOKEN_EXPIRY_SECONDS = 60 * 60
REFRESH_TOKEN_EXPIRY_SECONDS = 30 * 24 * 60 * 60


class AuthorizationRequestError(Exception):
    """The login page's request can't be completed (unknown, expired, or no access)."""


@dataclass
class PendingAuthorization:
    """An /authorize request waiting for the user to log in on the React page."""
    client_id: str
    client_name: str | None
    params: AuthorizationParams
    expires_at: float


def _same_resource(a: str, b: str) -> bool:
    return a.rstrip("/") == b.rstrip("/")


class CocosOAuthProvider(InMemoryOAuthProvider):
    def __init__(
        self,
        *,
        base_url: str,
        login_page_url: str,
        user_exists: Callable[[str], bool],
    ):
        """
        base_url: public URL of the backend (OAuth endpoints live at its root).
        login_page_url: the React page that collects the user's credentials.
        user_exists: username -> whether the account still exists. Checked on
            refresh, so deleting an account cuts off its MCP clients.
        """
        super().__init__(
            base_url=base_url,
            client_registration_options=ClientRegistrationOptions(
                enabled=True,
                valid_scopes=sorted(MCP_SCOPES),
                default_scopes=sorted(MCP_SCOPES),
            ),
            revocation_options=RevocationOptions(enabled=True),
        )
        self.login_page_url = login_page_url
        self.user_exists = user_exists
        self.pending: dict[str, PendingAuthorization] = {}

    # --- helpers ---------------------------------------------------------

    @property
    def resource_url(self) -> str | None:
        """The MCP endpoint's URL; the audience of every token we issue.
        Set by FastMCP when it builds the HTTP app (set_mcp_path)."""
        return str(self._resource_url) if self._resource_url else None

    def _purge_expired_pending(self) -> None:
        now = time.time()
        for request_id in [k for k, v in self.pending.items() if v.expires_at < now]:
            del self.pending[request_id]

    def _issue_tokens(
        self, client_id: str, subject: str, scopes: list[str]
    ) -> OAuthToken:
        audience = self.resource_url
        if audience is None:
            raise TokenError("server_error", "MCP resource URL is not configured.")

        access_token = create_access_token(
            username=subject,
            scopes=scopes,
            purpose=TokenPurpose.MCP,
            expires_delta=timedelta(seconds=ACCESS_TOKEN_EXPIRY_SECONDS),
            audience=audience,
            extra_claims={"client_id": client_id},
        )

        refresh_value = secrets.token_urlsafe(48)
        self.refresh_tokens[refresh_value] = RefreshToken(
            token=refresh_value,
            client_id=client_id,
            scopes=scopes,
            expires_at=int(time.time() + REFRESH_TOKEN_EXPIRY_SECONDS),
            resource=audience,
            subject=subject,
        )

        return OAuthToken(
            access_token=access_token,
            token_type="Bearer",
            expires_in=ACCESS_TOKEN_EXPIRY_SECONDS,
            refresh_token=refresh_value,
            scope=" ".join(scopes),
        )

    # --- step 4: /authorize ----------------------------------------------

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        """Instead of approving straight away, park the request and send the
        user to our login page. The SDK has already checked the client and
        its redirect_uri."""
        if client.client_id is None or client.client_id not in self.clients:
            raise AuthorizeError(
                error="unauthorized_client",
                error_description="Client is not registered.",
            )

        # RFC 8707: a client asking for a token for some other resource
        # would get one we refuse anyway; fail early instead
        if params.resource and self.resource_url and not _same_resource(
            params.resource, self.resource_url
        ):
            raise AuthorizeError(
                error="invalid_request",
                error_description="Unknown resource.",
            )

        self._purge_expired_pending()

        request_id = secrets.token_urlsafe(32)
        self.pending[request_id] = PendingAuthorization(
            client_id=client.client_id,
            client_name=client.client_name,
            params=params,
            expires_at=time.time() + PENDING_REQUEST_EXPIRY_SECONDS,
        )

        return f"{self.login_page_url}?{urlencode({'request_id': request_id})}"

    # --- step 5: the login page ------------------------------------------

    def get_pending(self, request_id: str) -> PendingAuthorization | None:
        """What the login page shows the user before they log in."""
        self._purge_expired_pending()
        return self.pending.get(request_id)

    def complete_authorization(self, request_id: str, username: str) -> str:
        """Called once the login page has verified the user's password.
        Issues a one-time code and returns the URL to send the browser back to."""
        self._purge_expired_pending()

        # pop: a request can only be completed once
        pending = self.pending.pop(request_id, None)
        if pending is None:
            raise AuthorizationRequestError("expired")

        granted = scopes_for(TokenPurpose.MCP)
        if pending.params.scopes:
            granted &= set(pending.params.scopes)

        if not granted:
            raise AuthorizationRequestError("no_access")

        code_value = secrets.token_urlsafe(32)
        self.auth_codes[code_value] = AuthorizationCode(
            code=code_value,
            scopes=sorted(granted),
            expires_at=time.time() + AUTH_CODE_EXPIRY_SECONDS,
            client_id=pending.client_id,
            code_challenge=pending.params.code_challenge,
            redirect_uri=pending.params.redirect_uri,
            redirect_uri_provided_explicitly=pending.params.redirect_uri_provided_explicitly,
            resource=pending.params.resource,
            subject=username,
        )

        return construct_redirect_uri(
            str(pending.params.redirect_uri), code=code_value, state=pending.params.state
        )

    # --- step 6: /token --------------------------------------------------

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        # load_authorization_code (inherited) already checked client and expiry,
        # and the SDK checked the PKCE code_verifier against code_challenge
        if authorization_code.code not in self.auth_codes:
            raise TokenError("invalid_grant", "Authorization code not found or already used.")
        del self.auth_codes[authorization_code.code]  # one-time use

        if client.client_id is None or not authorization_code.subject:
            raise TokenError("invalid_grant", "Authorization code is incomplete.")

        return self._issue_tokens(
            client.client_id, authorization_code.subject, authorization_code.scopes
        )

    async def exchange_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: RefreshToken,
        scopes: list[str],
    ) -> OAuthToken:
        requested = set(scopes) if scopes else set(refresh_token.scopes)
        if not requested.issubset(refresh_token.scopes):
            raise TokenError(
                "invalid_scope", "Requested scopes exceed those originally granted."
            )

        # Rotation: the old refresh token is spent either way
        self._revoke_internal(refresh_token_str=refresh_token.token)

        if client.client_id is None or not refresh_token.subject:
            raise TokenError("invalid_grant", "Refresh token is incomplete.")

        # Re-check the user: deleted -> no tokens; narrowed MCP_SCOPES apply too
        if not self.user_exists(refresh_token.subject):
            raise TokenError("invalid_grant", "User no longer exists.")

        granted = requested & scopes_for(TokenPurpose.MCP)
        if not granted:
            raise TokenError("invalid_grant", "User no longer has access.")

        return self._issue_tokens(client.client_id, refresh_token.subject, sorted(granted))

    # --- step 7: every /mcp request --------------------------------------

    async def load_access_token(self, token: str) -> AccessToken | None:  # type: ignore[override]
        audience = self.resource_url
        if audience is None:
            return None  # fail closed

        payload = decode_access_token(token, TokenPurpose.MCP, audience=audience)
        if payload is None:
            return None

        return AccessToken(
            token=token,
            client_id=str(payload.get("client_id", "")),
            scopes=sorted(payload["scopes"]),
            expires_at=int(payload["exp"]),
            resource=audience,
            subject=payload["sub"],
        )

    # revoke_token (inherited) revokes refresh tokens. Access tokens are
    # stateless JWTs, so a revoked one stays valid until it expires (1 hour).


def redirect_host(params: AuthorizationParams) -> str:
    """Host the user will be sent back to, shown on the login page so they can
    spot a client they didn't start."""
    return urlsplit(str(params.redirect_uri)).netloc or str(params.redirect_uri)
