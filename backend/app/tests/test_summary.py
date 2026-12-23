from datetime import date, datetime, timezone
from decimal import Decimal

import store
from models import Customer, Order, OrderStatus, Payment, PaymentMethod

# A Wednesday. Its week runs Mon 21 to Sun 27; next week Mon 28 to Sun 3 Jan.
TODAY = date(2026, 12, 23)


def utc(y, m, d, h=18):
    return datetime(y, m, d, h, tzinfo=timezone.utc)


def add_order(db, customer, *, total, ordered, due, status=OrderStatus.PENDING, delivered_at=None, payments=()):
    order = Order(customer=customer, item_name="Prenda", total=Decimal(total), order_date=ordered, due_date=due,
                  status=status, delivered_at=delivered_at)
    for amount, paid_at, method in payments:
        order.payments.append(Payment(amount=Decimal(amount), paid_at=paid_at, method=method))
    db.add(order)
    db.commit()
    return order


def test_summary_counts_money_by_payment_date_and_sales_by_order_date(db):
    ana = Customer(name="Ana", phone="55 1234 5678")
    db.add(ana)
    # Ordered in November, paid half then and half in December, delivered in December
    add_order(db, ana, total=1000, ordered=date(2026, 11, 20), due=date(2026, 12, 5), status=OrderStatus.DELIVERED,
              delivered_at=utc(2026, 12, 5),
              payments=[(500, utc(2026, 11, 20), PaymentMethod.CASH), (500, utc(2026, 12, 5), PaymentMethod.TRANSFER)])
    # Ordered in December, deposit only
    add_order(db, ana, total=3000, ordered=date(2026, 12, 10), due=date(2026, 12, 27),
              payments=[(1000, utc(2026, 12, 10), PaymentMethod.CASH)])
    # Cancelled: not a sale
    add_order(db, ana, total=900, ordered=date(2026, 12, 11), due=date(2026, 12, 30), status=OrderStatus.CANCELLED)

    s = store.summary(db, today=TODAY)

    assert s.month.month == "2026-12"
    assert s.month.collected == Decimal(1500)
    assert s.month.collected_previous == Decimal(500)
    assert s.month.collected_by_method[PaymentMethod.CASH] == Decimal(1000)
    assert s.month.collected_by_method[PaymentMethod.TRANSFER] == Decimal(500)
    assert (s.month.booked, s.month.booked_orders) == (Decimal(3000), 1)
    assert (s.month.booked_previous, s.month.booked_orders_previous) == (Decimal(1000), 1)
    assert s.month.delivered == 1

    assert [m.month for m in s.year][:2] == ["2026-01", "2026-02"] and len(s.year) == 12
    november, december = s.year[10], s.year[11]
    assert (november.collected, november.booked, november.booked_orders) == (Decimal(500), Decimal(1000), 1)
    assert (december.collected, december.delivered) == (Decimal(1500), 1)


def test_payments_count_in_the_business_time_zone(db):
    ana = Customer(name="Ana", phone="55 1234 5678")
    db.add(ana)
    # 1 Dec 03:00 UTC is still 30 Nov in Mexico City
    add_order(db, ana, total=800, ordered=date(2026, 11, 30), due=date(2026, 12, 20),
              payments=[(800, datetime(2026, 12, 1, 3, tzinfo=timezone.utc), PaymentMethod.CASH)])
    s = store.summary(db, today=TODAY)
    assert s.month.collected == 0
    assert s.month.collected_previous == Decimal(800)


def test_summary_open_orders_by_week(db):
    ana = Customer(name="Ana", phone="55 1234 5678")
    db.add(ana)
    add_order(db, ana, total=700, ordered=date(2026, 12, 1), due=date(2026, 12, 15))                       # late
    add_order(db, ana, total=350, ordered=date(2026, 12, 1), due=date(2026, 12, 22), status=OrderStatus.READY)
    add_order(db, ana, total=2800, ordered=date(2026, 12, 1), due=date(2026, 12, 27),
              payments=[(800, utc(2026, 12, 1), PaymentMethod.CASH)])                                       # Sunday
    add_order(db, ana, total=1600, ordered=date(2026, 12, 1), due=date(2027, 1, 3))                        # next Sunday
    add_order(db, ana, total=4000, ordered=date(2026, 12, 1), due=date(2027, 1, 4))                        # later
    add_order(db, ana, total=500, ordered=date(2026, 12, 1), due=date(2026, 12, 23), status=OrderStatus.DELIVERED,
              delivered_at=utc(2026, 12, 23))                                                               # not open

    s = store.summary(db, today=TODAY)

    assert s.week_start == date(2026, 12, 21)
    assert (s.this_week.orders, s.this_week.owed) == (3, Decimal(700 + 350 + 2000))
    assert (s.next_week.orders, s.next_week.owed) == (1, Decimal(1600))
    assert (s.late, s.ready, s.open_orders) == (1, 1, 5)
    assert s.owed == Decimal(700 + 350 + 2000 + 1600 + 4000)


def test_order_months_and_month_filter(db, logged_in):
    ana = Customer(name="Ana", phone="55 1234 5678")
    db.add(ana)
    add_order(db, ana, total=1000, ordered=date(2026, 10, 3), due=date(2026, 10, 20))
    add_order(db, ana, total=500, ordered=date(2026, 11, 2), due=date(2026, 11, 20))
    add_order(db, ana, total=900, ordered=date(2026, 11, 28), due=date(2026, 12, 20), status=OrderStatus.CANCELLED)
    add_order(db, ana, total=200, ordered=date(2026, 12, 1), due=date(2026, 12, 20))

    months = logged_in.get("/api/orders/months", params={"before": "2026-12-01"}).json()
    assert months == [
        {"month": "2026-11", "orders": 2, "total": 500.0},
        {"month": "2026-10", "orders": 1, "total": 1000.0},
    ]

    november = logged_in.get("/api/orders", params={"ordered_from": "2026-11-01", "ordered_before": "2026-12-01"}).json()
    assert sorted(o["total"] for o in november) == [500.0, 900.0]


def test_summary_endpoint_needs_a_session(client, logged_in):
    assert logged_in.get("/api/summary").status_code == 200
    logged_in.post("/api/logout")
    assert client.get("/api/summary").status_code == 401
