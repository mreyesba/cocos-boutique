import secrets
# SQLAlchemy models. Every class that inherits from database.Base is
# registered on Base.metadata, which main.py uses to create tables on startup.
import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base

# Pesos with centavos. Numeric, never float: money must add up exactly.
Money = Numeric(10, 2)


class User(Base):
    """Someone who can log in. For v1 that's the boutique's owner; accounts are
    created with `uv run python src/create_user.py`, there's no public sign-up."""
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password: Mapped[str] = mapped_column(String(255))  # bcrypt hash
    display_name: Mapped[str] = mapped_column(String(120))

    def profile(self) -> dict:
        """What the frontend knows about the logged-in user (/api/login, /api/me)."""
        return {"id": self.id, "username": self.username, "display_name": self.display_name}


class Customer(Base):
    __tablename__ = "customer"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    # Not unique: relatives often share a number
    phone: Mapped[str] = mapped_column(String(32), index=True)
    email: Mapped[str | None] = mapped_column(String(254))
    location: Mapped[str | None] = mapped_column(String(255))
    rfc: Mapped[str | None] = mapped_column(String(13))  # tax id, for invoices
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    # No cascade: a customer with orders can't be deleted (routes check it first)
    orders: Mapped[list["Order"]] = relationship(back_populates="customer", order_by="Order.due_date")


class OrderStatus(str, enum.Enum):
    PENDING = "pending"      # being made
    READY = "ready"          # done, waiting for pickup
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


# Orders that still need attention: shown on the home page, counted as owed
OPEN_STATUSES = (OrderStatus.PENDING, OrderStatus.READY)


# The order number customers see. Random, so it says nothing about how many
# orders there are and can't be guessed from another one. No 0/O or 1/I/L, so
# it survives being read aloud or typed into WhatsApp: 31^8 ≈ 850 billion codes.
FOLIO_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
FOLIO_LENGTH = 8


def new_folio() -> str:
    return "".join(secrets.choice(FOLIO_ALPHABET) for _ in range(FOLIO_LENGTH))


def normalize_folio(text: str) -> str:
    """'k7q4-m2xa', 'K7Q4 M2XA' -> 'K7Q4M2XA'."""
    return "".join(ch for ch in text.upper() if ch.isalnum())


class Order(Base):
    """One item made or sold for a customer. Several pieces for the same person
    are several orders; the UI groups them by customer."""
    __tablename__ = "order"
    __table_args__ = (
        CheckConstraint("total >= 0", name="order_total_not_negative"),
        CheckConstraint("due_date >= order_date", name="order_due_after_ordered"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Shown to people as XXXX-XXXX; id stays the internal key payments point at
    folio: Mapped[str] = mapped_column(String(FOLIO_LENGTH), unique=True, default=new_folio)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.id"), index=True)
    item_name: Mapped[str] = mapped_column(String(120))
    item_description: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    total: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, values_callable=lambda e: [m.value for m in e], name="order_status"),
        default=OrderStatus.PENDING,
        index=True,
    )
    order_date: Mapped[date] = mapped_column(Date)
    due_date: Mapped[date] = mapped_column(Date, index=True)
    # When it was handed over: set when the status becomes delivered, cleared
    # if that's undone. The other dates are plans; this one is a fact.
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    customer: Mapped[Customer] = relationship(back_populates="orders")
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="Payment.paid_at"
    )

    @property
    def paid(self) -> Decimal:
        return sum((p.amount for p in self.payments), Decimal("0"))

    @property
    def balance(self) -> Decimal:
        """What the customer still owes. Never stored, so it can't drift from
        the payments."""
        return self.total - self.paid


class PaymentMethod(str, enum.Enum):
    CASH = "cash"            # efectivo
    DEPOSIT = "deposit"      # depósito bancario
    TRANSFER = "transfer"    # transferencia (SPEI)
    OTHER = "other"          # not recorded, or anything else


class Payment(Base):
    """Money received for an order (a transaction): a deposit, a partial payment
    or the rest. Its id is the transaction id; order_id links it to its order."""
    __tablename__ = "payment"
    __table_args__ = (CheckConstraint("amount > 0", name="payment_amount_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("order.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal] = mapped_column(Money)
    method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, values_callable=lambda e: [m.value for m in e], name="payment_method"),
        default=PaymentMethod.OTHER,
        server_default=PaymentMethod.OTHER.value,
    )
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    note: Mapped[str | None] = mapped_column(String(255))

    order: Mapped[Order] = relationship(back_populates="payments")
