from datetime import timedelta

from conftest import OWNER_PASSWORD
from security import ALL_SCOPES, TokenPurpose, create_access_token


def test_login_sets_session_and_me_returns_profile(client, owner):
    response = client.post("/api/login", json={"username": " Owner ", "password": OWNER_PASSWORD})
    assert response.status_code == 200
    assert response.json() == {"id": owner.id, "username": "owner", "display_name": "Coco"}
    assert "access_token" in response.cookies

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["username"] == "owner"


def test_wrong_password_and_unknown_user_get_the_same_answer(client, owner):
    wrong = client.post("/api/login", json={"username": "owner", "password": "nope"})
    unknown = client.post("/api/login", json={"username": "ghost", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_data_routes_need_a_session(client):
    assert client.get("/api/customers").status_code == 401
    assert client.get("/api/orders").status_code == 401
    assert client.get("/api/me").status_code == 401


def test_logout_clears_the_session(logged_in):
    assert logged_in.post("/api/logout").status_code == 200
    logged_in.cookies.clear()  # TestClient keeps the expired cookie; a browser drops it
    assert logged_in.get("/api/me").status_code == 401


def test_mcp_token_is_not_a_session(client, owner):
    token = create_access_token("owner", ALL_SCOPES, TokenPurpose.MCP, audience="http://testserver/mcp")
    client.cookies.set("access_token", token)
    assert client.get("/api/customers").status_code == 401


def test_session_without_a_scope_is_forbidden(client, owner):
    token = create_access_token("owner", {"customers:read"}, TokenPurpose.WEB, expires_delta=timedelta(minutes=5))
    client.cookies.set("access_token", token)
    assert client.get("/api/customers").status_code == 200
    assert client.get("/api/orders").status_code == 403
