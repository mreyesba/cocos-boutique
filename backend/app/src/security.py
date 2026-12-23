"""Passwords, tokens and scopes.

Two kinds of token, both signed JWTs:
  * web: the browser session, in an httpOnly cookie set by /api/login
  * mcp: Bearer tokens for MCP clients, issued by the OAuth flow
         (oauth_provider.py) and bound to the MCP endpoint's URL ("aud")
A token records its purpose and is only accepted for that purpose.

Routes ask for scopes with Security(get_current_user, scopes=[...]). There are
no roles yet (every account is the owner), so a token's scopes depend only on
its purpose.
"""
import enum
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException, Request, status
from fastapi.security import SecurityScopes

from config import SECRET_KEY

ALGORITHM = "HS256"
SESSION_COOKIE = "access_token"
SESSION_HOURS = 12

CUSTOMERS_READ = "customers:read"
CUSTOMERS_WRITE = "customers:write"
ORDERS_READ = "orders:read"
ORDERS_WRITE = "orders:write"  # includes recording payments

ALL_SCOPES = frozenset({CUSTOMERS_READ, CUSTOMERS_WRITE, ORDERS_READ, ORDERS_WRITE})


class TokenPurpose(str, enum.Enum):
    WEB = "web"
    MCP = "mcp"


# The most each purpose may ever do. MCP gets everything for now: an assistant
# that can log orders and payments is the point. To make it read-only, drop the
# :write scopes here and the write tools in mcp_server.py stop working.
PURPOSE_SCOPES: dict[TokenPurpose, frozenset[str]] = {
    TokenPurpose.WEB: ALL_SCOPES,
    TokenPurpose.MCP: ALL_SCOPES,
}

MCP_SCOPES = PURPOSE_SCOPES[TokenPurpose.MCP]


def scopes_for(purpose: TokenPurpose) -> set[str]:
    return set(PURPOSE_SCOPES.get(purpose, frozenset()))


# --- passwords ---------------------------------------------------------------

def hash_password(plain_password: str) -> str:
    """bcrypt hash with a fresh salt embedded in the result."""
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


# A real hash to compare against when the username doesn't exist, so a login
# takes as long either way and timing doesn't reveal which usernames exist.
_DUMMY_HASH = hash_password("not-a-real-password")


def check_credentials(user, plain_password: str) -> bool:
    """True if `user` exists and the password matches. Pass user=None for an
    unknown username: it still spends the time of a real check."""
    if user is None:
        verify_password(plain_password, _DUMMY_HASH)
        return False
    return verify_password(plain_password, user.password)


# --- tokens ------------------------------------------------------------------

_RESERVED_CLAIMS = {"sub", "scope", "purpose", "exp", "aud"}


def create_access_token(
    username: str,
    scopes: set[str] | list[str],
    purpose: TokenPurpose,
    expires_delta: timedelta = timedelta(hours=SESSION_HOURS),
    audience: str | None = None,
    extra_claims: dict | None = None,
) -> str:
    purpose = TokenPurpose(purpose)
    excess = set(scopes) - PURPOSE_SCOPES[purpose]
    if excess:
        raise ValueError(f"Scopes {sorted(excess)} not allowed for {purpose.value} tokens")

    claims = {
        "sub": username,
        "scope": " ".join(sorted(set(scopes))),  # OAuth convention: space-separated
        "purpose": purpose.value,
        "exp": int((datetime.now(timezone.utc) + expires_delta).timestamp()),
    }
    if audience is not None:
        claims["aud"] = audience
    if extra_claims:
        clash = _RESERVED_CLAIMS & set(extra_claims)
        if clash:
            raise ValueError(f"extra_claims may not set {sorted(clash)}")
        claims.update(extra_claims)

    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str, purpose: TokenPurpose, audience: str | None = None) -> dict | None:
    """Claims of a valid token issued for `purpose` (and `audience`, if given),
    with "scopes" as a set; None if anything is off. A token with an "aud" only
    passes when the caller names that audience, so MCP tokens never work as
    session cookies."""
    purpose = TokenPurpose(purpose)
    try:
        payload = jwt.decode(
            token, SECRET_KEY, algorithms=[ALGORITHM], audience=audience,
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        return None

    if not isinstance(payload.get("sub"), str) or not isinstance(payload.get("scope"), str):
        return None
    if payload.get("purpose") != purpose.value:
        return None

    payload["scopes"] = set(payload["scope"].split()) & PURPOSE_SCOPES[purpose]
    return payload


def authenticate_token(token: str | None, required_scopes, purpose: TokenPurpose) -> str:
    """Username of a valid token carrying every required scope; else 401/403."""
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Inicia sesión para continuar")
    payload = decode_access_token(token, purpose)
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Tu sesión terminó; vuelve a entrar")
    if set(required_scopes) - payload["scopes"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esto")
    return payload["sub"]


def get_current_user(security_scopes: SecurityScopes, request: Request) -> str:
    """Username from the session cookie. Use Depends(get_current_user) for any
    logged-in user, Security(get_current_user, scopes=[...]) to require scopes."""
    return authenticate_token(request.cookies.get(SESSION_COOKIE), security_scopes.scopes, TokenPurpose.WEB)
