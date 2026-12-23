from fastapi import APIRouter, Depends, Security
from sqlalchemy.orm import Session

import schemas
import store
from database import get_db
from security import ORDERS_READ, get_current_user

router = APIRouter(prefix="/api/summary", tags=["summary"])


@router.get("", response_model=schemas.Summary, dependencies=[Security(get_current_user, scopes=[ORDERS_READ])])
def summary(db: Session = Depends(get_db)):
    """The dashboard: orders due this week and next, and this month's and this
    year's money, in the business's time zone."""
    return store.summary(db)
