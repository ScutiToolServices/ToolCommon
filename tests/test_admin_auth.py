"""First-run setup, password checks, reset, and the closed state before setup."""

import logging

import pytest
from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from scuti_tool_common.admin import Backends, Usage, register
from scuti_tool_common.admin_auth import AdminAuth, AuthError
from scuti_tool_common.middleware import TokenMiddleware
from scuti_tool_common.tokens import TokenStore

PASSWORD = "first-admin-pass"


async def code_from_log(auth, caplog) -> str:
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        await auth.log_setup_code(logging.getLogger("t"))
    return caplog.messages[-1].rsplit(" ", 1)[1]


def client_for(auth, tmp_path):
    async def status():
        return []

    tokens = TokenStore(tmp_path / "tokens.json", "t_")
    mcp = FastMCP("t")
    register(mcp, service="Test", auth=auth, usage=Usage(), backends=Backends(tmp_path / "b.json"),
             tokens=tokens, status=status, slots=[])
    app = mcp.streamable_http_app()
    app.add_middleware(TokenMiddleware, tokens=tokens, auth=auth)
    return TestClient(app), tokens


async def test_setup_opens_the_service_once(tmp_path, caplog):
    auth = AdminAuth(tmp_path)
    old = await code_from_log(auth, caplog)
    code = await code_from_log(auth, caplog)  # a restart before setup rotates the code
    client, tokens = client_for(auth, tmp_path)
    token = tokens.create("a")["token"]

    assert client.get("/admin/state").json() == {"needs_setup": True}
    assert client.get("/admin/status", headers={"X-Admin-Password": PASSWORD}).status_code == 401
    assert client.get("/api/x", headers={"X-Internal-Token": token}).status_code == 403
    assert client.post("/admin/setup", json={"code": old, "password": PASSWORD}).status_code == 401
    assert client.post("/admin/setup", json={"code": code, "password": "short"}).status_code == 422
    assert client.post("/admin/setup", content=b"x" * 5000).status_code == 413

    assert client.post("/admin/setup", json={"code": code, "password": PASSWORD}).status_code == 200
    assert client.post("/admin/setup", json={"code": code, "password": "another-pass-1"}).status_code == 409
    assert client.get("/admin/status", headers={"X-Admin-Password": PASSWORD}).status_code == 200
    assert client.get("/api/x").status_code == 401
    assert client.get("/api/x", headers={"X-Internal-Token": token}).status_code == 404
    assert PASSWORD.encode() not in (tmp_path / "admin.db").read_bytes()

    caplog.clear()
    await auth.log_setup_code(logging.getLogger("t"))
    assert not caplog.messages


async def test_repeated_wrong_passwords_are_throttled(tmp_path, caplog):
    auth = AdminAuth(tmp_path)
    assert auth.setup(await code_from_log(auth, caplog), PASSWORD)
    client, _ = client_for(auth, tmp_path)
    for _ in range(5):
        assert client.get("/admin/status", headers={"X-Admin-Password": "wrong-password"}).status_code == 401
    assert client.get("/admin/status", headers={"X-Admin-Password": PASSWORD}).status_code == 429


def test_reset_replaces_only_the_password(tmp_path):
    auth = AdminAuth(tmp_path)
    assert auth.setup(auth.reset_password(), PASSWORD)
    tokens = TokenStore(tmp_path / "tokens.json", "t_")
    made = tokens.create("a")

    code = auth.reset_password()

    assert auth.needs_setup() and not auth.check_password(PASSWORD)
    assert tokens.lookup(made["token"])
    assert auth.setup(code, "second-admin-pass") and auth.check_password("second-admin-pass")
    with pytest.raises(AuthError):
        auth.setup(code, PASSWORD)


def test_admin_store_without_a_token_store_is_refused(tmp_path):
    with pytest.raises(ValueError):
        TokenMiddleware(None, None, AdminAuth(tmp_path))
