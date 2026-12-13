# ToolCommon

`scuti_tool_common`, shared by the tool services. See `README.md`.

## Agent instructions
This file is the one instruction file for every coding agent; `CLAUDE.md` only imports it (`@AGENTS.md`). Edit this file, never `CLAUDE.md`.

## Commands
- Test: `uv run pytest -q` (on this machine set `UV_CACHE_DIR=D:/User/.uv-cache`)

## Rules
- Nothing tool-specific: no model, no tool name, no setting of one service.
- Services pin a commit, so a change here reaches a service only when it moves its pin.
- The page in `web/` uses relative URLs only and ships inside the wheel.
- Error messages hold no paths, addresses or tokens. Blocking IO stays off the event loop.
- Commit with `214214011+scutiii2@users.noreply.github.com`.
