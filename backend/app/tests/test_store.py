"""Customers, orders and payments through the REST API."""
from datetime import date, timedelta

import pytest

TODAY = date.today()


def make_customer(client, **overrides):
    body = {"name": "Ana López", "phone": "55 1234 5678", **overrides}
    response = client.post("/api/customers", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def make_order(client, customer_id, **overrides):
    body = {
        "customer_id": customer_id,
        "item_name": "Vestido de gala",
        "total": 2500,
        "due_date": (TODAY + timedelta(days=10)).isoformat(),
        **overrides,
    }
    response = client.post("/api/orders", json=body)
    assert response.status_code == 201, response.text
    return response.json()


# --- customers -----------------------------------------------------------------

def test_customer_optional_fields_blank_to_null_and_rfc_normalised(logged_in):
    c = make_customer(logged_in, email="", location="  ", rfc="loap 900101 ab1")
    assert c["email"] is None and c["location"] is None
    assert c["rfc"] == "LOAP900101AB1"


@pytest.mark.parametrize("field,value", [
    ("phone", "12"),
    ("phone", "call me"),
    ("email", "not-an-email"),
    ("rfc", "ABC"),
    ("name", "   "),
])
def test_customer_validation(logged_in, field, value):
    response = logged_in.post("/api/customers", json={"name": "Ana", "phone": "5512345678", field: value})
    assert response.status_code == 422


def test_customer_search_matches_name_phone_and_email(logged_in):
    make_customer(logged_in, name="Ana López", phone="5511112222")
    make_customer(logged_in, name="Bruno Ruiz", phone="5533334444", email="bruno@example.com")

    names = lambda q: [c["name"] for c in logged_in.get("/api/customers", params={"q": q}).json()]  # noqa: E731
    assert names("ana") == ["Ana López"]
    assert names("3333") == ["Bruno Ruiz"]
    assert names("example.com") == ["Bruno Ruiz"]
    assert names("%") == []  # wildcards are matched literally
    assert len(names("")) == 2


def test_customer_update_changes_only_sent_fields_and_can_clear(logged_in):
    c = make_customer(logged_in, email="ana@example.com", location="Centro")
    updated = logged_in.patch(f"/api/customers/{c['id']}", json={"location": None}).json()
    assert updated["location"] is None
    assert updated["email"] == "ana@example.com"
    assert logged_in.patch(f"/api/customers/{c['id']}", json={"name": None}).status_code == 400


def test_customer_with_orders_cannot_be_deleted(logged_in):
    c = make_customer(logged_in)
    make_order(logged_in, c["id"])
    assert logged_in.delete(f"/api/customers/{c['id']}").status_code == 409

    lonely = make_customer(logged_in, name="Sin pedidos")
    assert logged_in.delete(f"/api/customers/{lonely['id']}").status_code == 204
    assert logged_in.get(f"/api/customers/{lonely['id']}").status_code == 404


# --- orders and payments -------------------------------------------------------

def test_order_with_deposit_starts_with_a_payment(logged_in):
    c = make_customer(logged_in)
    order = make_order(logged_in, c["id"], total="2500.50", deposit=1000)
    assert order["status"] == "pending"
    assert order["order_date"] == TODAY.isoformat()
    assert (order["total"], order["paid"], order["balance"]) == (2500.5, 1000.0, 1500.5)
    assert [p["note"] for p in order["payments"]] == ["Anticipo"]
    assert order["customer_name"] == "Ana López"


@pytest.mark.parametrize("overrides", [
    {"due_date": (TODAY - timedelta(days=1)).isoformat()},   # due before ordered
    {"deposit": 3000},                                       # more than the total
    {"total": -5},
    {"total": "10.123"},                                     # sub-centavo
])
def test_order_validation(logged_in, overrides):
    c = make_customer(logged_in)
    body = {"customer_id": c["id"], "item_name": "Falda", "total": 2500,
            "due_date": (TODAY + timedelta(days=3)).isoformat(), **overrides}
    assert logged_in.post("/api/orders", json=body).status_code == 422


def test_order_for_unknown_customer_is_404(logged_in):
    body = {"customer_id": 999999, "item_name": "Falda", "total": 1, "due_date": TODAY.isoformat()}
    assert logged_in.post("/api/orders", json=body).status_code == 404


def test_payments_bring_the_balance_down_but_not_below_zero(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"], total=1000)
    oid = order["id"]

    after = logged_in.post(f"/api/orders/{oid}/payments", json={"amount": 400, "note": "efectivo"}).json()
    assert after["balance"] == 600.0

    too_much = logged_in.post(f"/api/orders/{oid}/payments", json={"amount": 600.01})
    assert too_much.status_code == 400

    paid_off = logged_in.post(f"/api/orders/{oid}/payments", json={"amount": 600}).json()
    assert paid_off["balance"] == 0.0

    undone = logged_in.delete(f"/api/orders/{oid}/payments/{paid_off['payments'][0]['id']}").json()
    assert undone["balance"] == 400.0
    assert logged_in.post(f"/api/orders/{oid}/payments", json={"amount": 0}).status_code == 422


def test_total_cannot_drop_below_what_was_paid(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"], total=1000, deposit=800)
    assert logged_in.patch(f"/api/orders/{order['id']}", json={"total": 700}).status_code == 400
    assert logged_in.patch(f"/api/orders/{order['id']}", json={"total": 800}).json()["balance"] == 0.0


def test_status_flow_and_cancelled_orders_take_no_payments(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"])
    oid = order["id"]
    assert logged_in.patch(f"/api/orders/{oid}", json={"status": "ready"}).json()["status"] == "ready"
    assert logged_in.patch(f"/api/orders/{oid}", json={"status": "shipped"}).status_code == 422
    assert logged_in.patch(f"/api/orders/{oid}", json={"status": "cancelled"}).status_code == 200
    assert logged_in.post(f"/api/orders/{oid}/payments", json={"amount": 10}).status_code == 400


def test_patch_rejects_due_date_before_order_date(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"])
    bad = (TODAY - timedelta(days=2)).isoformat()
    assert logged_in.patch(f"/api/orders/{order['id']}", json={"due_date": bad}).status_code == 400


def test_order_filters(logged_in):
    ana = make_customer(logged_in)["id"]
    bruno = make_customer(logged_in, name="Bruno Ruiz")["id"]
    soon = make_order(logged_in, ana, item_name="Blusa", due_date=(TODAY + timedelta(days=2)).isoformat())
    later = make_order(logged_in, bruno, item_name="Saco", due_date=(TODAY + timedelta(days=20)).isoformat())
    logged_in.patch(f"/api/orders/{later['id']}", json={"status": "ready"})

    ids = lambda **params: [o["id"] for o in logged_in.get("/api/orders", params=params).json()]  # noqa: E731
    assert ids() == [soon["id"], later["id"]]  # soonest due first
    assert ids(status="ready") == [later["id"]]
    assert ids(status=["pending", "ready"]) == [soon["id"], later["id"]]
    assert ids(customer_id=bruno) == [later["id"]]
    assert ids(due_before=(TODAY + timedelta(days=5)).isoformat()) == [soon["id"]]
    assert ids(q="bruno") == [later["id"]]
    assert ids(q="blusa") == [soon["id"]]


def test_customer_bundle_totals_count_open_orders_only(logged_in):
    c = make_customer(logged_in)["id"]
    make_order(logged_in, c, total=1000, deposit=300)                    # owes 700
    make_order(logged_in, c, total=500)                                  # owes 500
    done = make_order(logged_in, c, total=900)
    logged_in.patch(f"/api/orders/{done['id']}", json={"status": "delivered"})

    detail = logged_in.get(f"/api/customers/{c}").json()
    assert len(detail["orders"]) == 3
    assert (detail["open_orders"], detail["balance"]) == (2, 1200.0)

    row = logged_in.get("/api/customers").json()[0]
    assert (row["open_orders"], row["balance"]) == (2, 1200.0)


def test_deleting_an_order_takes_its_payments(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"], deposit=100)
    assert logged_in.delete(f"/api/orders/{order['id']}").status_code == 204
    assert logged_in.get(f"/api/orders/{order['id']}").status_code == 404


def test_payment_method_is_recorded_and_defaults_to_other(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"], total=1000, deposit=200, deposit_method="cash")
    assert [p["method"] for p in order["payments"]] == ["cash"]

    after = logged_in.post(f"/api/orders/{order['id']}/payments", json={"amount": 300, "method": "transfer"}).json()
    after = logged_in.post(f"/api/orders/{order['id']}/payments", json={"amount": 100}).json()
    assert [p["method"] for p in after["payments"]] == ["cash", "transfer", "other"]

    bad = logged_in.post(f"/api/orders/{order['id']}/payments", json={"amount": 1, "method": "bitcoin"})
    assert bad.status_code == 422


def test_delivered_at_is_set_on_delivery_and_cleared_when_undone(logged_in):
    order = make_order(logged_in, make_customer(logged_in)["id"])
    oid = order["id"]
    assert order["delivered_at"] is None

    delivered = logged_in.patch(f"/api/orders/{oid}", json={"status": "delivered"}).json()
    assert delivered["delivered_at"] is not None

    # Editing something else keeps the delivery time
    noted = logged_in.patch(f"/api/orders/{oid}", json={"notes": "Entregado en tienda"}).json()
    assert noted["delivered_at"] == delivered["delivered_at"]
    again = logged_in.patch(f"/api/orders/{oid}", json={"status": "delivered"}).json()
    assert again["delivered_at"] == delivered["delivered_at"]

    undone = logged_in.patch(f"/api/orders/{oid}", json={"status": "ready"}).json()
    assert undone["delivered_at"] is None


def test_orders_get_a_random_folio_that_finds_them(logged_in):
    import re
    customer = make_customer(logged_in)
    a = make_order(logged_in, customer["id"])
    b = make_order(logged_in, customer["id"])
    for order in (a, b):
        assert re.fullmatch(r"[23456789ABCDEFGHJKMNPQRSTUVWXYZ]{8}", order["folio"])
    assert a["folio"] != b["folio"]

    # Search accepts it as people type it: lowercase, with a dash or spaces
    typed = f"{a['folio'][:4].lower()}-{a['folio'][4:].lower()}"
    found = logged_in.get("/api/orders", params={"q": typed}).json()
    assert [o["id"] for o in found] == [a["id"]]


def test_a_folio_collision_draws_a_new_one(logged_in, monkeypatch):
    import store
    customer = make_customer(logged_in)
    first = make_order(logged_in, customer["id"])
    draws = iter([first["folio"], "ZZZZ2222"])
    monkeypatch.setattr(store, "new_folio", lambda: next(draws))
    second = make_order(logged_in, customer["id"], deposit=100)
    assert second["folio"] == "ZZZZ2222"
    assert [p["amount"] for p in second["payments"]] == [100.0]
