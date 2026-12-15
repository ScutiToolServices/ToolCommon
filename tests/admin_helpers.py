"""An admin store that has already finished first-run setup."""

from scuti_tool_common.admin_auth import AdminAuth

PASSWORD = "test-admin-pass"


def ready_auth(data_dir) -> AdminAuth:
    auth = AdminAuth(data_dir)
    if auth.needs_setup():
        assert auth.setup(auth.reset_password(), PASSWORD)
    return auth
