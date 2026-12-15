"""What the shared package adds over Bard's copy: optional routes, the /admin mount and the data folder."""

import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path

import httpx
from mcp.server.fastmcp import FastMCP
from starlette.testclient import TestClient

from admin_helpers import PASSWORD, ready_auth
from scuti_tool_common.admin import Backends, Usage, mount_admin, register
from scuti_tool_common.runtime import Config, Setting, with_saved_data_path
from scuti_tool_common.tokens import TokenStore

PW = {"X-Admin-Password": PASSWORD}


def app_with(tmp_path, **extra):
    async def status():
        return []

    mcp = FastMCP("t")
    register(mcp, service="Test", auth=ready_auth(tmp_path), usage=Usage(), backends=Backends(tmp_path / "b.json"),
             tokens=TokenStore(tmp_path / "tokens.json", "t_"), status=status, slots=[], **extra)
    return mcp.streamable_http_app()


def test_optional_routes_are_absent_unless_given(tmp_path):
    client = TestClient(app_with(tmp_path))
    assert client.post("/admin/download", headers=PW).status_code == 404
    assert client.get("/admin/settings", headers=PW).status_code == 404
    assert client.get("/admin/status", headers=PW).json()["download"] is False


def test_download_runs_hides_errors_and_needs_the_password(tmp_path):
    calls = []

    async def download():
        calls.append(1)
        if len(calls) > 1:
            raise RuntimeError("C:/secret/path token=abc")

    client = TestClient(app_with(tmp_path, download=download))
    assert client.get("/admin/status", headers=PW).json()["download"] is True
    assert client.post("/admin/download").status_code == 401 and not calls
    assert client.post("/admin/download", headers=PW).json()["ok"] is True
    failed = client.post("/admin/download", headers=PW)
    assert failed.status_code == 503 and "secret" not in failed.text


async def test_a_second_download_gets_409_while_one_runs(tmp_path):
    release = asyncio.Event()

    async def download():
        await release.wait()

    transport = httpx.ASGITransport(app=app_with(tmp_path, download=download))
    async with httpx.AsyncClient(transport=transport, base_url="http://test", headers=PW) as client:
        first = asyncio.create_task(client.post("/admin/download"))
        await asyncio.sleep(0.05)
        second = await client.post("/admin/download")
        release.set()
        assert second.status_code == 409 and (await first).status_code == 200


def test_settings_route_reads_and_saves(tmp_path):
    config = Config(tmp_path / "settings.json", [Setting("limit", "Limit", "int", 5, minimum=1, maximum=10)])
    client = TestClient(app_with(tmp_path, config=config))
    assert client.get("/admin/settings").status_code == 401
    assert client.put("/admin/settings", headers=PW, json={"values": {"limit": 7}}).status_code == 200
    assert config.get("limit") == 7
    assert client.put("/admin/settings", headers=PW, json={"values": {"limit": 99}}).status_code == 422
    assert client.put("/admin/settings", headers=PW, json=[]).status_code == 422


def test_admin_page_is_served_and_a_service_icon_wins(tmp_path):
    override = tmp_path / "icons"
    override.mkdir()
    (override / "icon.png").write_bytes(b"mine")
    app = app_with(tmp_path)
    mount_admin(app, override)
    client = TestClient(app)
    page = client.get("/admin/")
    assert page.status_code == 200 and 'id="download-model"' in page.text
    assert client.get("/admin/playground.js").status_code == 200
    assert client.get("/admin/icon.png").content == b"mine"
    assert client.get("/admin/service-icon.png").status_code == 200
    assert client.get("/admin/%2e%2e/admin.py").status_code == 404
    assert client.get("/admin/status", headers=PW).status_code == 200  # the API route still wins over the files


def test_no_tool_name_in_the_package():
    package = Path(__file__).parents[1] / "src" / "scuti_tool_common"
    for path in package.rglob("*"):
        if path.suffix in {".py", ".html", ".js"}:
            text = path.read_text("utf-8").lower()
            assert not re.search(r"\b(bard|paradee|scribe)\b", text), path.name


@dataclass(frozen=True)
class Folders:
    data_dir: Path
    config_dir: Path | None = None


def test_saved_data_path_moves_data_and_keeps_settings(tmp_path):
    assert with_saved_data_path(Folders(tmp_path)) == Folders(tmp_path)
    (tmp_path / "settings.json").write_text(json.dumps({"data_path": str(tmp_path / "moved")}), "utf-8")
    assert with_saved_data_path(Folders(tmp_path)) == Folders(tmp_path / "moved", tmp_path)
