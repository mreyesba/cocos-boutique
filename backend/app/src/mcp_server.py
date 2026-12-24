"""MCP server: the boutique's customers, orders and payments as tools, behind
OAuth (oauth_provider.py).

Requests to /mcp need a valid MCP token (FastMCP answers the rest with the 401
that starts the OAuth flow), and each tool needs a scope. The tools call the
same store functions as the REST API, so the same rules apply (no overpaying,
no deleting customers with orders...).
"""
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.auth import require_scopes
from pydantic import Field, ValidationError
from sqlalchemy import select

import config
import models
import schemas
import store
from database import SessionLocal
from models import OPEN_STATUSES, OrderStatus, PaymentMethod
from oauth_provider import CocosOAuthProvider
from security import CUSTOMERS_READ, CUSTOMERS_WRITE, ORDERS_READ, ORDERS_WRITE


def _user_exists(username: str) -> bool:
    with SessionLocal() as db:
        return db.scalar(select(models.User.id).where(models.User.username == username)) is not None


oauth_provider = CocosOAuthProvider(
    base_url=config.BACKEND_PUBLIC_URL,
    login_page_url=f"{config.FRONTEND_URL}/oauth2.0/mcp",
    user_exists=_user_exists,
)

mcp = FastMCP(
    "Coco’s boutique de disfraces",
    instructions=(
        "Customers, orders and payments of a shop that makes and sells costumes, mostly for children. "
        "Each order is one item (usually a costume) for one customer; "
        "a customer's orders together are their 'bundle'. Money is in Mexican pesos. "
        "Order status goes pending -> ready -> delivered, or cancelled. "
        "People refer to an order by its folio, 8 letters and digits shown as XXXX-XXXX "
        "(e.g. K7Q4-M2XA): look it up with get_order_by_folio, and quote the folio, not the id. "
        "Look a customer up with search_customers before creating one, to avoid duplicates."
    ),
    auth=oauth_provider,
)


@contextmanager
def _session():
    """A database session whose errors come back to the client as tool errors."""
    db = SessionLocal()
    try:
        yield db
    except store.StoreError as exc:
        raise ToolError(str(exc)) from exc
    except ValidationError as exc:
        raise ToolError("; ".join(f"{'.'.join(map(str, e['loc'])) or 'input'}: {e['msg']}" for e in exc.errors())) from exc
    finally:
        db.close()


def _json(model) -> dict | list:
    if isinstance(model, list):
        return [m.model_dump(mode="json") for m in model]
    return model.model_dump(mode="json")


# --- customers -----------------------------------------------------------------

@mcp.tool(auth=require_scopes(CUSTOMERS_READ))
def search_customers(query: Annotated[str, Field(description="Part of a name, phone or email; empty lists everyone")] = "") -> list[dict]:
    """Find customers. Each result includes their open orders and what they owe."""
    with _session() as db:
        return _json(store.list_customers(db, query, limit=50))


@mcp.tool(auth=require_scopes(CUSTOMERS_READ))
def get_customer(customer_id: int) -> dict:
    """A customer with all their orders (and payments) and their total balance."""
    with _session() as db:
        return _json(store.get_customer(db, customer_id))


@mcp.tool(auth=require_scopes(CUSTOMERS_WRITE))
def create_customer(
    name: str,
    phone: str,
    email: str | None = None,
    location: str | None = None,
    rfc: Annotated[str | None, Field(description="Mexican tax id, 12-13 characters")] = None,
) -> dict:
    """Add a customer. Search first: the same person shouldn't be added twice."""
    with _session() as db:
        data = schemas.CustomerCreate(name=name, phone=phone, email=email, location=location, rfc=rfc)
        return _json(store.create_customer(db, data))


# --- orders --------------------------------------------------------------------

@mcp.tool(auth=require_scopes(ORDERS_READ))
def list_orders(
    status: Annotated[list[OrderStatus] | None, Field(description="Filter by status; omit for all")] = None,
    customer_id: int | None = None,
    due_before: Annotated[date | None, Field(description="Only orders due on or before this date")] = None,
    query: Annotated[str | None, Field(description="Matches item name, description or customer name")] = None,
) -> list[dict]:
    """Orders, soonest due first, with total, paid and balance."""
    with _session() as db:
        return _json(store.list_orders(db, statuses=status, customer_id=customer_id, due_before=due_before, q=query, limit=100))


@mcp.tool(auth=require_scopes(ORDERS_READ))
def orders_overview() -> dict:
    """What needs attention today: overdue orders, orders due in the next 7 days,
    orders ready for pickup, and the total owed on open orders."""
    with _session() as db:
        today = store.business_today(db)
        open_orders = store.list_orders(db, statuses=list(OPEN_STATUSES))
    brief = lambda o: {  # noqa: E731
        "id": o.id, "folio": o.folio, "customer": o.customer_name, "item": o.item_name,
        "due_date": o.due_date.isoformat(), "status": o.status.value, "balance": float(o.balance),
    }
    return {
        "today": today.isoformat(),
        "overdue": [brief(o) for o in open_orders if o.due_date < today and o.status == OrderStatus.PENDING],
        "due_next_7_days": [brief(o) for o in open_orders
                            if today <= o.due_date <= today + timedelta(days=7) and o.status == OrderStatus.PENDING],
        "ready_for_pickup": [brief(o) for o in open_orders if o.status == OrderStatus.READY],
        "total_owed": float(sum((o.balance for o in open_orders), Decimal("0"))),
    }


@mcp.tool(auth=require_scopes(ORDERS_READ))
def sales_summary() -> dict:
    """The dashboard numbers. This month: money collected (payments received,
    with the split by payment method), sales booked (orders taken, by order
    date) and orders delivered, each with last month's figure to compare.
    Also what's owed on open orders, orders due this week and next, and the
    same money figures for every month of this year. Collected is real income;
    booked is sales that may not be paid yet."""
    with _session() as db:
        return _json(store.summary(db))


@mcp.tool(auth=require_scopes(ORDERS_READ))
def get_order_by_folio(
    folio: Annotated[str, Field(description="The order number people use, e.g. K7Q4-M2XA; case and dash don't matter")],
) -> dict:
    """One order, found by its folio, with its payments."""
    with _session() as db:
        return _json(store.get_order_by_folio(db, folio))


@mcp.tool(auth=require_scopes(ORDERS_READ))
def get_order(order_id: int) -> dict:
    """One order with its payments."""
    with _session() as db:
        return _json(store.get_order(db, order_id))


@mcp.tool(auth=require_scopes(ORDERS_WRITE))
def create_order(
    customer_id: int,
    item_name: str,
    total: Annotated[Decimal, Field(description="Price in pesos")],
    due_date: date,
    item_description: str | None = None,
    notes: str | None = None,
    order_date: Annotated[date | None, Field(description="Defaults to today")] = None,
    deposit: Annotated[Decimal | None, Field(description="Paid up front; recorded as the first payment")] = None,
    deposit_method: PaymentMethod = PaymentMethod.OTHER,
) -> dict:
    """Create an order (one item) for an existing customer."""
    with _session() as db:
        fields = dict(customer_id=customer_id, item_name=item_name, total=total, due_date=due_date,
                      item_description=item_description, notes=notes, deposit=deposit, deposit_method=deposit_method)
        if order_date is not None:
            fields["order_date"] = order_date
        return _json(store.create_order(db, schemas.OrderCreate(**fields)))


@mcp.tool(auth=require_scopes(ORDERS_WRITE))
def set_order_status(order_id: int, status: OrderStatus) -> dict:
    """Move an order along: pending -> ready -> delivered, or cancelled."""
    with _session() as db:
        return _json(store.update_order(db, order_id, schemas.OrderUpdate(status=status)))


@mcp.tool(auth=require_scopes(ORDERS_WRITE))
def record_payment(
    order_id: int,
    amount: Annotated[Decimal, Field(description="Pesos received; at most the order's balance")],
    method: Annotated[PaymentMethod, Field(description="cash, deposit (bank deposit), transfer (SPEI) or other")] = PaymentMethod.OTHER,
    note: str | None = None,
) -> dict:
    """Record money received for an order. Returns the order with its new balance."""
    with _session() as db:
        return _json(store.add_payment(db, order_id, schemas.PaymentCreate(amount=amount, method=method, note=note)))
