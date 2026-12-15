"""The three APIs a connection can speak: LocalRouter (the default), OpenAI and Anthropic."""

import httpx
from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from admin_helpers import PASSWORD, ready_auth
from scuti_tool_common.admin import Backends, Slot, Usage, register
from scuti_tool_common.tokens import TokenStore

REAL_CLIENT = httpx.AsyncClient
PW = {"X-Admin-Password": PASSWORD}


def make(tmp_path):
    async def probe(url, token):
        return "Reachable"

    async def status():
        return []

    backends = Backends(tmp_path / "backends.json")
    mcp = FastMCP("t")
    register(mcp, service="Test", auth=ready_auth(tmp_path), usage=Usage(), backends=backends,
             tokens=TokenStore(tmp_path / "tokens.json", "t_"), status=status,
             slots=[Slot("chat", "Chat", "help", probe, apis=("localrouter", "openai", "anthropic")),
                    Slot("plain", "Plain", "help", probe)])
    return TestClient(mcp.streamable_http_app()), backends


def test_a_provider_gets_its_own_address_and_needs_a_model(tmp_path):
    client, backends = make(tmp_path)
    assert client.put("/admin/backends/chat", headers=PW, json={"url": "", "api": "anthropic"}).status_code == 422
    saved = client.put("/admin/backends/chat", headers=PW,
                       json={"url": "", "api": "anthropic", "model": "m1", "token": "k"})
    assert saved.status_code == 200
    assert backends.get("chat") == ("https://api.anthropic.com", "k")
    assert backends.provider("chat") == ("anthropic", "m1")


def test_a_slot_refuses_an_api_it_cannot_use(tmp_path):
    client, _ = make(tmp_path)
    for body in ({"url": "", "api": "openai", "model": "m"}, {"url": "http://x:1", "api": "gemini"}):
        assert client.put("/admin/backends/plain", headers=PW, json=body).status_code == 422
    client.put("/admin/connections/oa", headers=PW, json={"url": "", "api": "openai", "token": "k"})
    assert client.put("/admin/backends/plain", headers=PW, json={"connection": "oa"}).status_code == 422
    assert client.put("/admin/backends/chat", headers=PW, json={"connection": "oa"}).status_code == 422
    assert client.put("/admin/backends/chat", headers=PW, json={"connection": "oa", "model": "m"}).status_code == 200


def test_a_saved_token_is_not_carried_to_another_api(tmp_path):
    client, backends = make(tmp_path)
    client.put("/admin/backends/chat", headers=PW, json={"url": "http://router:1", "token": "router-token"})
    client.put("/admin/backends/chat", headers=PW, json={"url": "", "api": "openai", "model": "m"})
    assert backends.token("chat") == ""
    client.put("/admin/connections/c", headers=PW, json={"url": "http://router:1", "token": "router-token"})
    client.put("/admin/connections/c", headers=PW, json={"url": "", "api": "openai"})
    assert backends.connection("c") == ("https://api.openai.com", "")


def test_the_test_button_asks_the_provider_for_the_model(tmp_path, monkeypatch):
    client, _ = make(tmp_path)
    seen = []

    def handler(request):
        seen.append((str(request.url), request.headers.get("x-api-key"), request.headers.get("authorization")))
        return httpx.Response(404 if "gone" in request.url.path else 200, json={})

    monkeypatch.setattr(httpx, "AsyncClient",
                        lambda **kw: REAL_CLIENT(transport=httpx.MockTransport(handler), **kw))
    body = {"url": "", "api": "anthropic", "model": "m1", "token": "k"}
    assert client.post("/admin/backends/chat/test", headers=PW, json=body).json()["ok"] is True
    assert seen[-1] == ("https://api.anthropic.com/v1/models/m1", "k", None)
    gone = client.post("/admin/backends/chat/test", headers=PW, json={**body, "api": "openai", "model": "gone/1"})
    assert gone.json() == {"ok": False, "message": "That model was not found (404)."}
    assert seen[-1] == ("https://api.openai.com/v1/models/gone%2F1", None, "Bearer k")
