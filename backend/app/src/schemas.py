"""Request and response shapes, shared by the REST routes and the MCP tools."""
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, PlainSerializer, model_validator

from models import OrderStatus, PaymentMethod


def _blank_to_none(value):
    """Forms send "" for an empty optional field; store that as NULL."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _strip(value):
    return value.strip() if isinstance(value, str) else value


_PHONE = re.compile(r"^\+?[\d\s\-().]{7,32}$")
# Personas morales: 3 letters, personas físicas: 4; then YYMMDD and a 3-character homoclave
_RFC = re.compile(r"^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$")


def _check_phone(value: str) -> str:
    if not _PHONE.match(value) or sum(c.isdigit() for c in value) < 7:
        raise ValueError("Escribe un teléfono de al menos 7 dígitos")
    return value


def _check_rfc(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.upper().replace(" ", "").replace("-", "")
    if not _RFC.match(value):
        raise ValueError("El RFC debe tener 12 o 13 caracteres, como XAXX010101000")
    return value


Name = Annotated[str, BeforeValidator(_strip), Field(min_length=1, max_length=120)]
Phone = Annotated[str, BeforeValidator(_strip), AfterValidator(_check_phone)]
OptionalText = Annotated[str | None, BeforeValidator(_blank_to_none)]
ShortOptionalText = Annotated[Annotated[str, Field(max_length=255)] | None, BeforeValidator(_blank_to_none)]
OptionalEmail = Annotated[EmailStr | None, BeforeValidator(_blank_to_none)]
OptionalRfc = Annotated[str | None, BeforeValidator(_blank_to_none), AfterValidator(_check_rfc)]

# Money in: up to 99,999,999.99 with at most 2 decimals. Out: a JSON number.
MoneyIn = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
PositiveMoneyIn = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
MoneyOut = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


# --- customers -----------------------------------------------------------------

class CustomerCreate(BaseModel):
    name: Name
    phone: Phone
    email: OptionalEmail = None
    location: ShortOptionalText = None
    rfc: OptionalRfc = None


class CustomerUpdate(BaseModel):
    """Only the fields sent are changed. Send null (or "") to clear an optional one."""
    name: Name | None = None
    phone: Phone | None = None
    email: OptionalEmail = None
    location: ShortOptionalText = None
    rfc: OptionalRfc = None


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str
    email: str | None
    location: str | None
    rfc: str | None
    created_at: datetime


class CustomerSummary(CustomerOut):
    """A row of the customer list: who they are and what's still open with them."""
    open_orders: int
    balance: MoneyOut  # owed across their open orders


# --- payments ------------------------------------------------------------------

class PaymentCreate(BaseModel):
    amount: PositiveMoneyIn
    method: PaymentMethod = PaymentMethod.OTHER
    note: ShortOptionalText = None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    amount: MoneyOut
    method: PaymentMethod
    paid_at: datetime
    note: str | None


# --- orders --------------------------------------------------------------------

class OrderCreate(BaseModel):
    customer_id: int
    item_name: Name
    item_description: OptionalText = None
    notes: OptionalText = None
    total: MoneyIn
    order_date: date = Field(default_factory=date.today)
    due_date: date
    # Money paid up front, recorded as the order's first payment
    deposit: PositiveMoneyIn | None = None
    deposit_method: PaymentMethod = PaymentMethod.OTHER

    @model_validator(mode="after")
    def _check(self):
        if self.due_date < self.order_date:
            raise ValueError("La fecha de entrega no puede ser antes de la fecha del pedido")
        if self.deposit is not None and self.deposit > self.total:
            raise ValueError("El anticipo no puede ser mayor que el total")
        return self


class OrderUpdate(BaseModel):
    """Only the fields sent are changed."""
    item_name: Name | None = None
    item_description: OptionalText = None
    notes: OptionalText = None
    total: MoneyIn | None = None
    status: OrderStatus | None = None
    order_date: date | None = None
    due_date: date | None = None


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    folio: str  # the order number people see; show it as XXXX-XXXX
    customer_id: int
    customer_name: str
    item_name: str
    item_description: str | None
    notes: str | None
    total: MoneyOut
    paid: MoneyOut
    balance: MoneyOut
    status: OrderStatus
    order_date: date
    due_date: date
    delivered_at: datetime | None
    created_at: datetime
    payments: list[PaymentOut]

    @classmethod
    def of(cls, order) -> "OrderOut":
        return cls.model_validate({
            **{f: getattr(order, f) for f in cls.model_fields if f not in ("customer_name", "payments")},
            "customer_name": order.customer.name,
            "payments": order.payments,
        })


class CustomerDetail(CustomerOut):
    """One customer with all their orders: the "bundle" view."""
    orders: list[OrderOut]
    open_orders: int
    balance: MoneyOut


# --- summary (dashboard) ----------------------------------------------------------

class OrderMonth(BaseModel):
    """One month of orders, by order date; total leaves out cancelled orders."""
    month: str  # YYYY-MM
    orders: int
    total: MoneyOut


class WeekLoad(BaseModel):
    orders: int
    owed: MoneyOut


class MonthSummary(BaseModel):
    month: str                          # YYYY-MM, the current month
    collected: MoneyOut                 # payments received this month
    collected_previous: MoneyOut        # ...and last month
    booked: MoneyOut                    # value of orders taken this month (not cancelled)
    booked_orders: int
    booked_previous: MoneyOut
    booked_orders_previous: int
    delivered: int                      # orders handed over this month
    collected_by_method: dict[PaymentMethod, MoneyOut]


class YearMonth(BaseModel):
    month: str  # YYYY-MM
    collected: MoneyOut
    booked: MoneyOut
    booked_orders: int
    delivered: int


class Summary(BaseModel):
    today: date
    week_start: date                    # Monday of this week
    owed: MoneyOut                      # balance on every open order
    open_orders: int
    this_week: WeekLoad                 # open orders due by Sunday, overdue included
    next_week: WeekLoad                 # open orders due next Monday to Sunday
    late: int                           # in progress and past their due date
    ready: int                          # finished, waiting to be picked up
    month: MonthSummary
    year: list[YearMonth]               # January to December of this year

