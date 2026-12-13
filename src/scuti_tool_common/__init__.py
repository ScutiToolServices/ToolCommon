"""Shared admin, token and settings package for the tool services.

Provides `admin` (register, mount_admin, Backends, Slot, Usage, ProbeError, check),
`tokens` (TokenStore), `middleware` (TokenMiddleware), `runtime` (Config, Setting,
LiveSettings, as_getter, load_env_file, with_saved_data_path) and `identity`
(owner_from_context). Generic: no model, tool-specific setting or tool name lives here.
"""
