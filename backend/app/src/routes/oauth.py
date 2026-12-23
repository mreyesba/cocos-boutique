"""Endpoints behind the MCP login page (frontend /oauth2.0/mcp).

The page is opened by oauth_provider.authorize() with ?request_id=... It first
shows who is asking (GET .../request), then posts the user's credentials
(POST .../approve) and sends the browser to the returned redirect_url, which
carries the one-time code back to the MCP client.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from config import logger
from database import get_db
from mcp_server import oauth_provider
from oauth_provider import AuthorizationRequestError, redirect_host
from routes.auth import find_user
from security import check_credentials

router = APIRouter(tags=["oauth"])

EXPIRED_DETAIL = "Esta solicitud expiró. Vuelve a empezar desde tu cliente MCP."


class AuthorizationRequestInfo(BaseModel):
    client_name: str | None
    redirect_host: str
    scopes: list[str] | None


class ApproveRequest(BaseModel):
    request_id: str
    username: str
    password: str


class ApproveResponse(BaseModel):
    redirect_url: str


@router.get("/api/oauth/mcp/request", response_model=AuthorizationRequestInfo)
def get_authorization_request(request_id: str):
    """Who is asking for access, so the user can recognise (or reject) the client."""
    pending = oauth_provider.get_pending(request_id)
    if pending is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=EXPIRED_DETAIL)

    return AuthorizationRequestInfo(
        client_name=pending.client_name,
        redirect_host=redirect_host(pending.params),
        scopes=pending.params.scopes,
    )


@router.post("/api/oauth/mcp/approve", response_model=ApproveResponse)
def approve_authorization_request(params: ApproveRequest, db: Session = Depends(get_db)):
    """Checks the user's credentials and, if they're valid, completes the pending
    request. Wrong username and wrong password get the same answer, so this
    can't be used to find out which usernames exist.

    401: bad credentials (the page lets the user retry).
    400: the request expired or was already used; 403: no MCP access.
    Both end the request: the user has to start again from their client."""
    user = find_user(db, params.username)
    if not check_credentials(user, params.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario o contraseña incorrectos.")

    try:
        redirect_url = oauth_provider.complete_authorization(params.request_id, user.username)
    except AuthorizationRequestError as exc:
        if str(exc) == "no_access":
            logger.info(f"MCP authorization denied - no MCP access for user id={user.id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tu cuenta no tiene acceso al servidor MCP.",
            )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=EXPIRED_DETAIL)

    logger.info(f"MCP authorization approved for user id={user.id}")
    return ApproveResponse(redirect_url=redirect_url)
