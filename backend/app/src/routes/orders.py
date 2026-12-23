from datetime import date

from fastapi import APIRouter, Depends, Query, Security, status
from sqlalchemy.orm import Session

import schemas
import store
from database import get_db
from models import OrderStatus
from security import ORDERS_READ, ORDERS_WRITE, get_current_user

router = APIRouter(prefix="/api/orders", tags=["orders"])

can_read = Security(get_current_user, scopes=[ORDERS_READ])
can_write = Security(get_current_user, scopes=[ORDERS_WRITE])


@router.get("", response_model=list[schemas.OrderOut], dependencies=[can_read])
def list_orders(
    status: list[OrderStatus] | None = Query(None, description="Repeat for several, e.g. ?status=pending&status=ready"),
    customer_id: int | None = None,
    due_before: date | None = Query(None, description="Due on or before this date"),
    ordered_from: date | None = Query(None, description="Ordered on or after this date"),
    ordered_before: date | None = Query(None, description="Ordered before this date"),
    q: str | None = Query(None, description="Matches item name, description or customer name"),
    db: Session = Depends(get_db),
):
    """Orders, soonest due first."""
    return store.list_orders(db, statuses=status, customer_id=customer_id, due_before=due_before,
                             ordered_from=ordered_from, ordered_before=ordered_before, q=q)


@router.get("/months", response_model=list[schemas.OrderMonth], dependencies=[can_read])
def order_months(
    before: date | None = Query(None, description="Only months starting before this date"),
    db: Session = Depends(get_db),
):
    """Months that have orders, newest first, with how many and their value."""
    return store.order_months(db, before=before)


@router.post("", response_model=schemas.OrderOut, status_code=status.HTTP_201_CREATED, dependencies=[can_write])
def create_order(data: schemas.OrderCreate, db: Session = Depends(get_db)):
    """New order; a deposit, if given, is recorded as its first payment."""
    return store.create_order(db, data)


@router.get("/{order_id}", response_model=schemas.OrderOut, dependencies=[can_read])
def get_order(order_id: int, db: Session = Depends(get_db)):
    return store.get_order(db, order_id)


@router.patch("/{order_id}", response_model=schemas.OrderOut, dependencies=[can_write])
def update_order(order_id: int, data: schemas.OrderUpdate, db: Session = Depends(get_db)):
    """Edit fields or move it along: pending -> ready -> delivered (or cancelled)."""
    return store.update_order(db, order_id, data)


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[can_write])
def delete_order(order_id: int, db: Session = Depends(get_db)):
    """Deletes the order and its payments. To keep the history, cancel it instead."""
    store.delete_order(db, order_id)


@router.post("/{order_id}/payments", response_model=schemas.OrderOut, status_code=status.HTTP_201_CREATED, dependencies=[can_write])
def add_payment(order_id: int, data: schemas.PaymentCreate, db: Session = Depends(get_db)):
    """Record money received; can't exceed the balance. Returns the updated order."""
    return store.add_payment(db, order_id, data)


@router.delete("/{order_id}/payments/{payment_id}", response_model=schemas.OrderOut, dependencies=[can_write])
def delete_payment(order_id: int, payment_id: int, db: Session = Depends(get_db)):
    """Undo a payment recorded by mistake. Returns the updated order."""
    return store.delete_payment(db, order_id, payment_id)
