"""Prepare the data directory and launch a single unprivileged server."""

import os
import pwd
import sys
from pathlib import Path


def main():
    if not os.environ.get("STOCL_ACCESS_PASSWORD", "").strip():
        raise SystemExit("Set STOCL_ACCESS_PASSWORD to start the hosted Stocl container.")
    if not (os.environ.get("STOCL_PUBLIC_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL")):
        raise SystemExit("Set STOCL_PUBLIC_ORIGIN or deploy on Render to start the hosted Stocl container.")

    os.umask(0o077)
    data_dir = Path(os.environ.get("STOCL_DATA_DIR", "/app/.stocl"))
    if not data_dir.is_absolute() or data_dir == Path("/"):
        raise SystemExit("STOCL_DATA_DIR must be an absolute data directory.")
    data_dir.mkdir(parents=True, exist_ok=True)
    if os.geteuid() == 0:
        user = pwd.getpwnam("stocl")
        os.chown(data_dir, user.pw_uid, user.pw_gid)
        data_dir.chmod(0o700)
        os.initgroups(user.pw_name, user.pw_gid)
        os.setgid(user.pw_gid)
        os.setuid(user.pw_uid)

    os.execv(sys.executable, [
        sys.executable, "-m", "uvicorn", "server:app", "--host", "0.0.0.0",
        "--port", os.environ.get("PORT", "10000"), "--workers", "1", "--proxy-headers",
    ])


if __name__ == "__main__":
    main()
