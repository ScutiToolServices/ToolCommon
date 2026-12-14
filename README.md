# ToolCommon

`scuti_tool_common`: the admin page, caller tokens, live settings and saved model connections (LocalRouter-compatible, OpenAI or Anthropic) shared by the tool
services. It holds no model and no tool-specific setting. Python 3.12 or newer.

```bash
uv add "scuti-tool-common @ https://github.com/ScutiToolServices/ToolCommon/archive/<commit>.tar.gz"
```

## Use

```python
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from scuti_tool_common.admin import Backends, Slot, Usage, mount_admin, register
from scuti_tool_common.middleware import TokenMiddleware
from scuti_tool_common.tokens import TokenStore

data = Path(".data")
password = os.environ["SERVICE_ADMIN_PASSWORD"]
mcp = FastMCP("example")
tokens = TokenStore(data / "tokens.json", "ex_")


async def status() -> list[dict[str, str]]:
    return [{"label": "Engine", "value": "ready"}]


async def probe(url: str, token: str) -> str:
    return "Reachable"


async def download() -> None:
    ...  # fetch the built-in model


register(mcp, service="Example", admin_password=password, usage=Usage(), backends=Backends(data / "backends.json"),
         tokens=tokens, status=status, download=download,
         slots=[Slot("speech", "Speech", "Empty runs the built-in model", probe, "", True)])
app = mcp.streamable_http_app()
mount_admin(app, override_dir=None)  # a folder holding your own icon.png and service-icon.png
app.add_middleware(TokenMiddleware, tokens=tokens)
```

| Module | Provides |
|---|---|
| `admin` | `register` (the `/admin/*` routes), `mount_admin` (the page), `Backends`, `Slot`, `Usage`, `check`, `ProbeError` |
| `tokens`, `middleware` | Hashed caller tokens; 401 and 429 on protected paths |
| `runtime` | `Setting`, `Config`, `LiveSettings`, `load_env_file`, `with_saved_data_path` |
| `identity` | `owner_from_context` for MCP tools |

`register` adds `/admin/settings` only when given `config`, and `/admin/download` (with its button on the page) only
when given `download`.

## Tests

```bash
uv run pytest -q
```
