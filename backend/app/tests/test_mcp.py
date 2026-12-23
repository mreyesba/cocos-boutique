"""The MCP server end to end: OAuth sign-in as an MCP client does it, then tool
calls over /mcp with the token it got."""
import base64
import hashlib
import json
import secrets
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

import config
import mcp_server
from conftest import OWNER_PASSWORD
from database import get_db
from main import app

REDIRECT_URI = "http://localhost:33418/callback"


@pytest.fixture
def mcp_client(db, owner, monkeypatch):
    """A client on the backend's public URL (tokens are bound to it), with the
    lifespan running (the MCP session manager needs it) and every database
    access, the tools' included, on the test transaction."""
    monkeypatch.setattr(mcp_server, "SessionLocal", lambda: db)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, base_url=config.BACKEND_PUBLIC_URL) as client:
        yield client
    app.dependency_overrides.clear()


def sign_in(client, password=OWNER_PASSWORD) -> dict:
    """Steps 3-6 of the flow in oauth_provider.py. Returns the /token response."""
    registered = client.post("/register", json={
        "redirect_uris": [REDIRECT_URI], "client_name": "Test client",
        "token_endpoint_auth_method": "none",
        "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
    })
    assert registered.status_code == 201, registered.text
    client_id = registered.json()["client_id"]

    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    authorize = client.get("/authorize", params={
        "client_id": client_id, "redirect_uri": REDIRECT_URI, "response_type": "code",
        "code_challenge": challenge, "code_challenge_method": "S256", "state": "xyz",
        "resource": f"{config.BACKEND_PUBLIC_URL}/mcp",
    }, follow_redirects=False)
    assert authorize.status_code in (302, 307), authorize.text
    login_page = urlsplit(authorize.headers["location"])
    assert f"{login_page.scheme}://{login_page.netloc}{login_page.path}" == f"{config.FRONTEND_URL}/oauth2.0/mcp"
    request_id = parse_qs(login_page.query)["request_id"][0]

    info = client.get("/api/oauth/mcp/request", params={"request_id": request_id})
    assert info.json()["client_name"] == "Test client"

    approve = client.post("/api/oauth/mcp/approve", json={
        "request_id": request_id, "username": "owner", "password": password,
    })
    if approve.status_code != 200:
        return {"approve_status": approve.status_code}
    back = urlsplit(approve.json()["redirect_url"])
    query = parse_qs(back.query)
    assert query["state"] == ["xyz"]

    token = client.post("/token", data={
        "grant_type": "authorization_code", "code": query["code"][0], "redirect_uri": REDIRECT_URI,
        "client_id": client_id, "code_verifier": verifier,
        "resource": f"{config.BACKEND_PUBLIC_URL}/mcp",
    })
    assert token.status_code == 200, token.text
    return token.json()


class McpSession:
    """Just enough of the streamable-HTTP MCP protocol to call tools."""

    def __init__(self, client, access_token):
        self.client, self.next_id = client, 1
        self.headers = {"Authorization": f"Bearer {access_token}",
                        "Accept": "application/json, text/event-stream"}
        init = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                       "clientInfo": {"name": "test", "version": "0"}})
        assert "result" in init, init
        self.client.post("/mcp", headers=self.headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})

    def rpc(self, method, params=None):
        response = self.client.post("/mcp", headers=self.headers,
                                    json={"jsonrpc": "2.0", "id": self.next_id, "method": method, "params": params or {}})
        self.next_id += 1
        assert response.status_code == 200, response.text
        if "mcp-session-id" in response.headers:
            self.headers["mcp-session-id"] = response.headers["mcp-session-id"]
        if response.headers["content-type"].startswith("text/event-stream"):
            data = [line[5:].strip() for line in response.text.splitlines() if line.startswith("data:")]
            return json.loads(data[-1])
        return response.json()

    def call(self, tool, **arguments):
        """Tool result as data; raises ToolFailed with the message if the tool errored."""
        result = self.rpc("tools/call", {"name": tool, "arguments": arguments})["result"]
        text = result["content"][0]["text"] if result.get("content") else ""
        if result.get("isError"):
            raise ToolFailed(text)
        if "structuredContent" in result:
            content = result["structuredContent"]
            return content.get("result", content) if set(content) == {"result"} else content
        return json.loads(text)


class ToolFailed(Exception):
    pass


def test_mcp_without_a_token_starts_oauth(mcp_client):
    response = mcp_client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response.status_code == 401
    assert "resource_metadata" in response.headers["www-authenticate"]

    metadata = mcp_client.get("/.well-known/oauth-authorization-server")
    assert metadata.status_code == 200
    assert metadata.json()["authorization_endpoint"].endswith("/authorize")


def test_wrong_password_on_the_sign_in_page(mcp_client):
    assert sign_in(mcp_client, password="wrong") == {"approve_status": 401}


def test_session_cookie_is_not_an_mcp_token(mcp_client):
    login = mcp_client.post("/api/login", json={"username": "owner", "password": OWNER_PASSWORD})
    cookie = login.cookies["access_token"]
    response = mcp_client.post("/mcp", headers={"Authorization": f"Bearer {cookie}"},
                               json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response.status_code == 401


def test_tools_over_mcp(mcp_client):
    token = sign_in(mcp_client)
    assert token["token_type"].lower() == "bearer" and token["refresh_token"]
    session = McpSession(mcp_client, token["access_token"])

    tools = {t["name"] for t in session.rpc("tools/list")["result"]["tools"]}
    assert {"search_customers", "create_customer", "create_order", "record_payment",
            "orders_overview", "set_order_status"} <= tools

    customer = session.call("create_customer", name="Lucía Gómez", phone="5512345678")
    assert session.call("search_customers", query="lucía")[0]["id"] == customer["id"]

    due = (date.today() + timedelta(days=3)).isoformat()
    order = session.call("create_order", customer_id=customer["id"], item_name="Vestido",
                         total=1200, due_date=due, deposit=200)
    assert order["balance"] == 1000.0

    assert session.call("record_payment", order_id=order["id"], amount=500)["balance"] == 500.0
    with pytest.raises(ToolFailed, match="mayor que el saldo"):
        session.call("record_payment", order_id=order["id"], amount=501)

    overview = session.call("orders_overview")
    assert [o["id"] for o in overview["due_next_7_days"]] == [order["id"]]
    assert overview["total_owed"] == 500.0

    assert session.call("set_order_status", order_id=order["id"], status="ready")["status"] == "ready"
    assert [o["id"] for o in session.call("orders_overview")["ready_for_pickup"]] == [order["id"]]

    with pytest.raises(ToolFailed, match="RFC"):
        session.call("create_customer", name="X", phone="5512345678", rfc="nope")
    with pytest.raises(ToolFailed, match="No existe"):
        session.call("get_order", order_id=999999)


def test_refresh_token_rotates(mcp_client):
    token = sign_in(mcp_client)
    client_id = mcp_server.oauth_provider.refresh_tokens[token["refresh_token"]].client_id
    refreshed = mcp_client.post("/token", data={
        "grant_type": "refresh_token", "refresh_token": token["refresh_token"], "client_id": client_id,
    })
    assert refreshed.status_code == 200, refreshed.text
    again = mcp_client.post("/token", data={
        "grant_type": "refresh_token", "refresh_token": token["refresh_token"], "client_id": client_id,
    })
    assert again.status_code in (400, 401)  # the old one is spent
