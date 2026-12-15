# ToolCommon

`scuti_tool_common`: the admin page, caller tokens, live settings and saved model connections (LocalRouter-compatible, OpenAI or Anthropic) shared by the tool
services. It holds no model and no tool-specific setting. Python 3.12 or newer.

```bash
uv add "scuti-tool-common @ https://github.com/ScutiToolServices/ToolCommon/archive/<commit>.tar.gz"
```

## Use

```python
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from scuti_tool_common.admin import Backends, Slot, Usage, mount_admin, register
from scuti_tool_common.admin_auth import AdminAuth
from scuti_tool_common.middleware import TokenMiddleware
from scuti_tool_common.tokens import TokenStore

data = Path(".data")
auth = AdminAuth(data)
mcp = FastMCP("example")
tokens = TokenStore(data / "tokens.json", "ex_")


async def status() -> list[dict[str, str]]:
    return [{"label": "Engine", "value": "ready"}]


async def probe(url: str, token: str) -> str:
    return "Reachable"


async def download() -> None:
    ...  # fetch the built-in model


register(mcp, service="Example", auth=auth, usage=Usage(), backends=Backends(data / "backends.json"),
         tokens=tokens, status=status, download=download,
         slots=[Slot("speech", "Speech", "Empty runs the built-in model", probe, "", True)])
app = mcp.streamable_http_app()
mount_admin(app, override_dir=None)  # a folder holding your own icon.png and service-icon.png
app.add_middleware(TokenMiddleware, tokens=tokens, auth=auth)

mcp_lifespan = app.router.lifespan_context

@asynccontextmanager
async def lifespan(application):
    await auth.log_setup_code(logging.getLogger("example"))
    async with mcp_lifespan(application):
        yield

app.router.lifespan_context = lifespan
```

| Module | Provides |
|---|---|
| `admin` | `register` (the `/admin/*` routes), `mount_admin` (the page), `Backends`, `Slot`, `Usage`, `check`, `ProbeError` |
| `admin_auth` | SQLite password hash, one-time setup with a log code, and password reset |
| `tokens`, `middleware` | Hashed caller tokens; 401 and 429 on protected paths |
| `internal_token` | `load_internal_token()` reads or creates the file named by `SERVICE_INTERNAL_TOKEN_FILE`; pass it to `TokenMiddleware(..., internal_token=...)` |
| `runtime` | `Setting`, `Config`, `LiveSettings`, `load_env_file`, `with_saved_data_path` |
| `identity` | `owner_from_context` for MCP tools |

`register` adds `/admin/settings` only when given `config`, and `/admin/download` (with its button on the page) only
when given `download`.

The admin page starts in setup mode until you enter the code from the startup logs and choose a password. Admin APIs, including caller token creation, stay closed before setup. The password and setup code are stored only as hashes in `admin.db`. Keep this database alongside the other service data.

To reset the admin password, use the service's reset command. The shared command takes the effective data directory as its argument:

```bash
python -m scuti_tool_common.admin_auth <data-dir>
```

Use the code printed by the command while the service is running. If you restart before completing setup, use the new code from the startup logs. Resetting leaves caller tokens and settings in place.

## Tests

```bash
uv run pytest -q
```
