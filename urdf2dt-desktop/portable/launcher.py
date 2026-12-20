"""Portable app: the local API serving the built web UI, then the browser opens on it (plan phase 6).

Used from source (``python urdf2dt-desktop/portable/launcher.py``) and as the entry point of the
PyInstaller build (``build_portable.py``). Listens on 127.0.0.1 only. Close the window to stop it.
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

HOST = "127.0.0.1"


def bundle_root() -> Path:
    """Where the web build, the samples and the sources are: the PyInstaller data folder, or the repository."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parents[2]


def free_port(preferred: int) -> int:
    """The preferred port when it is free, otherwise any free port."""
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            try:
                probe.bind((HOST, port))
            except OSError:
                continue
            return int(probe.getsockname()[1])
    raise OSError("no free port on 127.0.0.1")


def wait_until_healthy(url: str, seconds: float = 20.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1) as reply:
                if reply.status == 200:
                    return True
        except OSError:
            time.sleep(0.2)
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="URDF2DT portable: API and web UI on this computer")
    parser.add_argument("--port", type=int, default=8765, help="preferred port (a free one is used if busy)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser (used by the tests)")
    parser.add_argument("--web-dist", type=Path, default=None, help="built web UI (default: the bundled one)")
    args = parser.parse_args(argv)

    root = bundle_root()
    os.environ.setdefault("URDF2DT_ROOT", str(root))  # the API reads the UR5 sample from here
    default_web = root / "web" if getattr(sys, "frozen", False) else root / "urdf2dt-web" / "dist"
    web = args.web_dist or default_web
    if not (web / "index.html").is_file():
        print(f"The web UI is missing from {web}. Build it first (see BUILD.md).", file=sys.stderr)
        return 1

    if not getattr(sys, "frozen", False):  # from source: the packages are in the repository, not installed
        sys.path[:0] = [str(root / "urdf2dt-core"), str(root / "urdf2dt-api")]
    # Imported here so that a missing module shows its name in the console, not a traceback at import.
    import uvicorn

    from urdf2dt_api.app import create_app

    port = free_port(args.port)
    url = f"http://{HOST}:{port}"
    config = uvicorn.Config(create_app(web), host=HOST, port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    if not wait_until_healthy(url):
        server.should_exit = True
        print("The API did not start.", file=sys.stderr)
        return 1
    print(f"URDF2DT is running at {url}")
    print("Close this window to stop it.")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        while thread.is_alive():
            thread.join(0.5)
    except KeyboardInterrupt:
        pass
    server.should_exit = True
    thread.join(5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
