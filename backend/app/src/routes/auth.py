from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

import config
import models
from config import logger
from database import get_db
from security import (
    SESSION_COOKIE,
    SESSION_HOURS,
    TokenPurpose,
    check_credentials,
    create_access_token,
    get_current_user,
    scopes_for,
)

router = APIRouter(tags=["auth"])


class Credentials(BaseModel):
    username: str
    password: str


def _set_session_cookie(response: Response, value: str, max_age: int) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=value,
        httponly=True,                   # JavaScript can't read it, so XSS can't steal it
        secure=config.IS_PRODUCTION,     # production: frontend and backend are different sites...
        samesite="none" if config.IS_PRODUCTION else "lax",  # ...so the cookie must be cross-site
        max_age=max_age,
    )


def find_user(db: Session, username: str) -> models.User | None:
    return db.scalar(select(models.User).where(models.User.username == username.strip().lower()))


@router.post("/api/login")
def login(response: Response, params: Credentials, db: Session = Depends(get_db)):
    user = find_user(db, params.username)
    # Same answer for unknown user and wrong password, so usernames can't be probed
    if not check_credentials(user, params.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos.")

    token = create_access_token(user.username, scopes_for(TokenPurpose.WEB), TokenPurpose.WEB)
    _set_session_cookie(response, token, SESSION_HOURS * 3600)
    logger.info(f"Login: user id={user.id}")
    return user.profile()


@router.post("/api/logout")
def logout(response: Response):
    _set_session_cookie(response, "", 0)
    return {"status": "ok"}


@router.get("/api/me")
def me(username: str = Depends(get_current_user), db: Session = Depends(get_db)):
    user = find_user(db, username)
    if user is None:  # account deleted since the cookie was issued
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Tu sesión terminó; vuelve a entrar")
    return user.profile()
