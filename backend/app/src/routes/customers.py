from fastapi import APIRouter, Depends, Security, status
from sqlalchemy.orm import Session

import schemas
import store
from database import get_db
from security import CUSTOMERS_READ, CUSTOMERS_WRITE, get_current_user

router = APIRouter(prefix="/api/customers", tags=["customers"])

can_read = Security(get_current_user, scopes=[CUSTOMERS_READ])
can_write = Security(get_current_user, scopes=[CUSTOMERS_WRITE])


@router.get("", response_model=list[schemas.CustomerSummary], dependencies=[can_read])
def list_customers(q: str | None = None, db: Session = Depends(get_db)):
    """Customers by name. q matches name, phone or email."""
    return store.list_customers(db, q)


@router.post("", response_model=schemas.CustomerOut, status_code=status.HTTP_201_CREATED, dependencies=[can_write])
def create_customer(data: schemas.CustomerCreate, db: Session = Depends(get_db)):
    return store.create_customer(db, data)


@router.get("/{customer_id}", response_model=schemas.CustomerDetail, dependencies=[can_read])
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    """The customer with all their orders and what they owe in total."""
    return store.get_customer(db, customer_id)


@router.patch("/{customer_id}", response_model=schemas.CustomerOut, dependencies=[can_write])
def update_customer(customer_id: int, data: schemas.CustomerUpdate, db: Session = Depends(get_db)):
    return store.update_customer(db, customer_id, data)


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[can_write])
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    """Only customers without orders; 409 otherwise."""
    store.delete_customer(db, customer_id)
