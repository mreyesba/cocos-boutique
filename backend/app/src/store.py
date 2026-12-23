"""Business rules for customers, orders and payments.

The REST routes and the MCP tools both call these, so a rule (no overpaying,
no deleting a customer who has orders...) holds whichever way a change comes
in. Errors are raised as NotFound / Invalid / Conflict; main.py turns them into
404 / 400 / 409 responses and mcp_server.py into tool errors.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

import config
import schemas
from models import OPEN_STATUSES, Customer, Order, OrderStatus, Payment, PaymentMethod, new_folio, normalize_folio


class StoreError(Exception):
    status_code = 400


class NotFound(StoreError):
    status_code = 404


class Invalid(StoreError):
    status_code = 400


class Conflict(StoreError):
    status_code = 409


def _like(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# --- customers -----------------------------------------------------------------

def _open_totals(db: Session, customer_ids: list[int]) -> dict[int, tuple[int, Decimal]]:
    """customer id -> (open orders, balance owed on them)."""
    if not customer_ids:
        return {}
    paid = (
        select(Payment.order_id, func.sum(Payment.amount).label("paid"))
        .group_by(Payment.order_id)
        .subquery()
    )
    rows = db.execute(
        select(
            Order.customer_id,
            func.count(Order.id),
            func.coalesce(func.sum(Order.total - func.coalesce(paid.c.paid, 0)), 0),
        )
        .outerjoin(paid, paid.c.order_id == Order.id)
        .where(Order.customer_id.in_(customer_ids), Order.status.in_(OPEN_STATUSES))
        .group_by(Order.customer_id)
    ).all()
    return {cid: (count, Decimal(balance)) for cid, count, balance in rows}


def list_customers(db: Session, q: str | None = None, limit: int = 200) -> list[schemas.CustomerSummary]:
    """Customers by name, optionally filtered by name, phone or email."""
    stmt = select(Customer).order_by(func.lower(Customer.name)).limit(limit)
    if q and q.strip():
        pattern = _like(q.strip())
        stmt = stmt.where(or_(
            Customer.name.ilike(pattern), Customer.phone.ilike(pattern), Customer.email.ilike(pattern),
        ))
    customers = db.scalars(stmt).all()
    totals = _open_totals(db, [c.id for c in customers])
    return [
        schemas.CustomerSummary(
            **schemas.CustomerOut.model_validate(c).model_dump(),
            open_orders=totals.get(c.id, (0, 0))[0],
            balance=totals.get(c.id, (0, Decimal("0")))[1],
        )
        for c in customers
    ]


def _get_customer(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise NotFound(f"No existe el cliente {customer_id}")
    return customer


def get_customer(db: Session, customer_id: int) -> schemas.CustomerDetail:
    customer = _get_customer(db, customer_id)
    orders = db.scalars(
        select(Order).where(Order.customer_id == customer_id)
        .options(selectinload(Order.payments), selectinload(Order.customer))
        .order_by(Order.due_date.desc(), Order.id.desc())
    ).all()
    open_orders = [o for o in orders if o.status in OPEN_STATUSES]
    return schemas.CustomerDetail(
        **schemas.CustomerOut.model_validate(customer).model_dump(),
        orders=[schemas.OrderOut.of(o) for o in orders],
        open_orders=len(open_orders),
        balance=sum((o.balance for o in open_orders), Decimal("0")),
    )


def create_customer(db: Session, data: schemas.CustomerCreate) -> schemas.CustomerOut:
    customer = Customer(**data.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return schemas.CustomerOut.model_validate(customer)


def update_customer(db: Session, customer_id: int, data: schemas.CustomerUpdate) -> schemas.CustomerOut:
    customer = _get_customer(db, customer_id)
    changes = data.model_dump(exclude_unset=True)
    for required in ("name", "phone"):
        if required in changes and changes[required] is None:
            raise Invalid(f"El campo {required} no puede quedar vacío")
    for field, value in changes.items():
        setattr(customer, field, value)
    db.commit()
    db.refresh(customer)
    return schemas.CustomerOut.model_validate(customer)


def delete_customer(db: Session, customer_id: int) -> None:
    customer = _get_customer(db, customer_id)
    if db.scalar(select(func.count(Order.id)).where(Order.customer_id == customer_id)):
        raise Conflict("Este cliente tiene pedidos, así que no se puede borrar: su historial se conserva.")
    db.delete(customer)
    db.commit()


# --- orders --------------------------------------------------------------------

def _order_query():
    return select(Order).options(selectinload(Order.payments), selectinload(Order.customer))


def _get_order(db: Session, order_id: int) -> Order:
    order = db.scalar(_order_query().where(Order.id == order_id))
    if order is None:
        raise NotFound(f"No existe el pedido {order_id}")
    return order


def list_orders(
    db: Session,
    *,
    statuses: list[OrderStatus] | None = None,
    customer_id: int | None = None,
    due_before: date | None = None,
    ordered_from: date | None = None,
    ordered_before: date | None = None,
    q: str | None = None,
    limit: int = 500,
) -> list[schemas.OrderOut]:
    """Orders soonest due first. statuses=None means every status. The order
    date range is ordered_from inclusive, ordered_before exclusive."""
    stmt = _order_query().order_by(Order.due_date, Order.id).limit(limit)
    if statuses:
        stmt = stmt.where(Order.status.in_(statuses))
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    if due_before is not None:
        stmt = stmt.where(Order.due_date <= due_before)
    if ordered_from is not None:
        stmt = stmt.where(Order.order_date >= ordered_from)
    if ordered_before is not None:
        stmt = stmt.where(Order.order_date < ordered_before)
    if q and q.strip():
        pattern = _like(q.strip())
        folio = normalize_folio(q)
        stmt = stmt.join(Order.customer).where(or_(
            Order.item_name.ilike(pattern), Order.item_description.ilike(pattern), Customer.name.ilike(pattern),
            *([Order.folio == folio] if folio else []),
        ))
    return [schemas.OrderOut.of(o) for o in db.scalars(stmt).all()]


def get_order(db: Session, order_id: int) -> schemas.OrderOut:
    return schemas.OrderOut.of(_get_order(db, order_id))


def get_order_by_folio(db: Session, folio: str) -> schemas.OrderOut:
    order = db.scalar(_order_query().where(Order.folio == normalize_folio(folio)))
    if order is None:
        raise NotFound(f"No existe el pedido con folio {folio.strip()}")
    return schemas.OrderOut.of(order)


def create_order(db: Session, data: schemas.OrderCreate) -> schemas.OrderOut:
    _get_customer(db, data.customer_id)
    order = Order(**data.model_dump(exclude={"deposit", "deposit_method"}), status=OrderStatus.PENDING)
    if data.deposit is not None:
        order.payments.append(Payment(amount=data.deposit, method=data.deposit_method, note="Anticipo"))
    # A repeated folio is about as likely as guessing a lottery number twice,
    # but the unique index would refuse it: draw again rather than fail
    # (a savepoint, so a retry doesn't throw away the rest of the transaction)
    for _ in range(5):
        order.folio = new_folio()
        try:
            with db.begin_nested():
                db.add(order)
                db.flush()
            break
        except IntegrityError:
            if db.scalar(select(func.count()).where(Order.folio == order.folio)) == 0:
                raise  # something else was wrong
    else:
        raise Conflict("No se pudo asignar un folio; inténtalo de nuevo.")
    db.commit()
    return get_order(db, order.id)


def update_order(db: Session, order_id: int, data: schemas.OrderUpdate) -> schemas.OrderOut:
    order = _get_order(db, order_id)
    changes = data.model_dump(exclude_unset=True)
    for required in ("item_name", "total", "status", "order_date", "due_date"):
        if required in changes and changes[required] is None:
            raise Invalid(f"El campo {required} no puede quedar vacío")

    order_date = changes.get("order_date", order.order_date)
    due_date = changes.get("due_date", order.due_date)
    if due_date < order_date:
        raise Invalid("La fecha de entrega no puede ser antes de la fecha del pedido")
    if "total" in changes and changes["total"] < order.paid:
        raise Invalid(f"El total no puede ser menor a lo ya pagado ({order.paid})")

    # Record when it was handed over; undoing a delivery clears it
    new_status = changes.get("status")
    if new_status == OrderStatus.DELIVERED and order.status != OrderStatus.DELIVERED:
        order.delivered_at = datetime.now(timezone.utc)
    elif new_status is not None and new_status != OrderStatus.DELIVERED:
        order.delivered_at = None

    for field, value in changes.items():
        setattr(order, field, value)
    db.commit()
    return get_order(db, order_id)


def delete_order(db: Session, order_id: int) -> None:
    db.delete(_get_order(db, order_id))  # its payments go with it
    db.commit()


# --- payments ------------------------------------------------------------------

def add_payment(db: Session, order_id: int, data: schemas.PaymentCreate) -> schemas.OrderOut:
    order = _get_order(db, order_id)
    if order.status == OrderStatus.CANCELLED:
        raise Invalid("El pedido está cancelado; no puede recibir pagos")
    if data.amount > order.balance:
        raise Invalid(f"El pago es mayor que el saldo ({order.balance})")
    order.payments.append(Payment(amount=data.amount, method=data.method, note=data.note))
    db.commit()
    return get_order(db, order_id)


def delete_payment(db: Session, order_id: int, payment_id: int) -> schemas.OrderOut:
    payment = db.get(Payment, payment_id)
    if payment is None or payment.order_id != order_id:
        raise NotFound(f"No existe el pago {payment_id} en el pedido {order_id}")
    db.delete(payment)
    db.commit()
    db.expire_all()
    return get_order(db, order_id)


# --- summary (dashboard) ----------------------------------------------------------

def _local(column):
    """A timestamptz column as the business's local time, for grouping by day or month."""
    return func.timezone(config.BUSINESS_TIMEZONE, column)


def business_today(db: Session) -> date:
    return db.scalar(select(func.date(_local(func.now()))))


def _month_start(day: date, months_back: int = 0) -> date:
    index = day.year * 12 + day.month - 1 - months_back
    return date(index // 12, index % 12 + 1, 1)


def _paid_subquery():
    return select(Payment.order_id, func.sum(Payment.amount).label("paid")).group_by(Payment.order_id).subquery()


def order_months(db: Session, *, before: date | None = None) -> list[schemas.OrderMonth]:
    """Months that have orders, newest first, by order date. `before`: only
    months that start before it (e.g. the 1st of this month for older months)."""
    month = func.date_trunc("month", Order.order_date)
    stmt = (
        select(
            month.label("month"),
            func.count(Order.id),
            func.coalesce(func.sum(case((Order.status != OrderStatus.CANCELLED, Order.total), else_=0)), 0),
        )
        .group_by(month)
        .order_by(month.desc())
    )
    if before is not None:
        stmt = stmt.where(Order.order_date < before)
    return [
        schemas.OrderMonth(month=m.strftime("%Y-%m"), orders=count, total=Decimal(total))
        for m, count, total in db.execute(stmt).all()
    ]


def summary(db: Session, today: date | None = None) -> schemas.Summary:
    """The numbers on the dashboard. Money received counts in the month it was
    paid; sales in the month the order was taken; deliveries when handed over."""
    today = today or business_today(db)
    week_start = today - timedelta(days=today.weekday())
    this_sunday = week_start + timedelta(days=6)
    next_sunday = this_sunday + timedelta(days=7)
    month_start = _month_start(today)
    previous_start = _month_start(today, 1)
    year_start = date(today.year, 1, 1)
    next_year = date(today.year + 1, 1, 1)

    # Open orders: what's owed, and what's due when
    paid = _paid_subquery()
    balance = Order.total - func.coalesce(paid.c.paid, 0)
    open_rows = db.execute(
        select(Order.status, Order.due_date, balance)
        .outerjoin(paid, paid.c.order_id == Order.id)
        .where(Order.status.in_(OPEN_STATUSES))
    ).all()
    this_week = [b for _, due, b in open_rows if due <= this_sunday]
    next_week = [b for _, due, b in open_rows if this_sunday < due <= next_sunday]

    # Payments by local month and method, this year and last December
    paid_month = func.date_trunc("month", _local(Payment.paid_at))
    payments = db.execute(
        select(paid_month, Payment.method, func.sum(Payment.amount))
        .where(_local(Payment.paid_at) >= min(previous_start, year_start), _local(Payment.paid_at) < next_year)
        .group_by(paid_month, Payment.method)
    ).all()
    collected: dict[date, Decimal] = {}
    by_method = {m: Decimal(0) for m in PaymentMethod}
    for month, method, amount in payments:
        key = month.date()
        collected[key] = collected.get(key, Decimal(0)) + amount
        if key == month_start:
            by_method[method] += amount

    order_month = func.date_trunc("month", Order.order_date)
    booked_rows = db.execute(
        select(order_month, func.count(Order.id), func.sum(Order.total))
        .where(Order.status != OrderStatus.CANCELLED,
               Order.order_date >= min(previous_start, year_start), Order.order_date < next_year)
        .group_by(order_month)
    ).all()
    booked = {m.date(): (count, Decimal(total)) for m, count, total in booked_rows}

    delivered_month = func.date_trunc("month", _local(Order.delivered_at))
    delivered = {
        m.date(): count
        for m, count in db.execute(
            select(delivered_month, func.count(Order.id))
            .where(Order.status == OrderStatus.DELIVERED,
                   _local(Order.delivered_at) >= min(previous_start, year_start),
                   _local(Order.delivered_at) < next_year)
            .group_by(delivered_month)
        ).all()
    }

    zero = Decimal(0)
    months = [date(today.year, m, 1) for m in range(1, 13)]
    return schemas.Summary(
        today=today,
        week_start=week_start,
        owed=sum((b for _, _, b in open_rows), zero),
        open_orders=len(open_rows),
        this_week=schemas.WeekLoad(orders=len(this_week), owed=sum(this_week, zero)),
        next_week=schemas.WeekLoad(orders=len(next_week), owed=sum(next_week, zero)),
        late=sum(1 for status, due, _ in open_rows if status == OrderStatus.PENDING and due < today),
        ready=sum(1 for status, _, _ in open_rows if status == OrderStatus.READY),
        month=schemas.MonthSummary(
            month=month_start.strftime("%Y-%m"),
            collected=collected.get(month_start, zero),
            collected_previous=collected.get(previous_start, zero),
            booked=booked.get(month_start, (0, zero))[1],
            booked_orders=booked.get(month_start, (0, zero))[0],
            booked_previous=booked.get(previous_start, (0, zero))[1],
            booked_orders_previous=booked.get(previous_start, (0, zero))[0],
            delivered=delivered.get(month_start, 0),
            collected_by_method=by_method,
        ),
        year=[
            schemas.YearMonth(
                month=m.strftime("%Y-%m"),
                collected=collected.get(m, zero),
                booked=booked.get(m, (0, zero))[1],
                booked_orders=booked.get(m, (0, zero))[0],
                delivered=delivered.get(m, 0),
            )
            for m in months
        ],
    )

