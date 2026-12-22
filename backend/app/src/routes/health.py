from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from config import logger
from database import get_db

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def liveness():
    """The process is up and serving requests. Never touches the database, so
    a database outage doesn't make the host restart a healthy API process."""
    return {"status": "ok"}


@router.get("/ready")
def readiness(response: Response, db: Session = Depends(get_db)):
    """The API can do real work: the database answers a trivial query.
    Returns 503 when it can't, so load balancers / uptime checks notice."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Readiness check failed: database unreachable")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "database": "unreachable"}
    return {"status": "ok", "database": "ok"}
