"""Portable app: the local API serving the built web UI, then the browser opens on it (plan phase 6).

Used from source (``python urdf2dt-desktop/portable/launcher.py``) and as the entry point of the
PyInstaller build (``build_portable.py``). Listens on 127.0.0.1 only. Close the window to stop it.
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

HOST = "127.0.0.1"

try:  # the loading screen the bootloader shows (Windows and Linux builds); absent when run from source
    import pyi_splash  # type: ignore[import-not-found]
except ImportError:
    pyi_splash = None


def splash(text: str | None) -> None:
    """Show a status line on the loading screen, or close it with None."""
    if pyi_splash is None or not pyi_splash.is_alive():
        return
    if text is None:
        pyi_splash.close()
    else:
        pyi_splash.update_text(text)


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
    parser.add_argument("--no-browser", action="store_true", help="serve only, open no window (used by the tests)")
    parser.add_argument("--browser", action="store_true", help="open in the web browser instead of the app window")
    parser.add_argument("--web-dist", type=Path, default=None, help="built web UI (default: the bundled one)")
    args = parser.parse_args(argv)
    try:
        return _run(args)
    finally:
        splash(None)  # never leave the loading screen up after a start-up error


def _log_to_file_without_console() -> None:
    """A windowed build has no console (stdout is None): keep messages in a log file instead."""
    if sys.stdout is None or sys.stderr is None:
        log = open(Path(tempfile.gettempdir()) / "urdf2dt.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def _run(args: argparse.Namespace) -> int:
    _log_to_file_without_console()
    root = bundle_root()
    os.environ.setdefault("URDF2DT_ROOT", str(root))  # the API reads the UR5 sample from here
    default_web = root / "web" if getattr(sys, "frozen", False) else root / "urdf2dt-web" / "dist"
    web = args.web_dist or default_web
    if not (web / "index.html").is_file():
        print(f"The web UI is missing from {web}. Build it first (see BUILD.md).", file=sys.stderr)
        return 1

    if not getattr(sys, "frozen", False):  # from source: the packages are in the repository, not installed
        sys.path[:0] = [str(root / "urdf2dt-core"), str(root / "urdf2dt-api")]
    splash("Loading the robot engine…  (1 of 3)")
    # Imported here so that a missing module shows its name in the console, not a traceback at import.
    import uvicorn

    from urdf2dt_api.app import create_app

    port = free_port(args.port)
    url = f"http://{HOST}:{port}"
    config = uvicorn.Config(create_app(web), host=HOST, port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    splash("Starting the local server…  (2 of 3)")
    thread.start()
    if not wait_until_healthy(url):
        server.should_exit = True
        print("The API did not start.", file=sys.stderr)
        return 1
    print(f"URDF2DT is running at {url}")
    if not args.no_browser and not args.browser:
        splash("Opening the URDF2DT window…  (3 of 3)")
        from app_window import run_window

        icon = root / "urdf2dt.ico" if getattr(sys, "frozen", False) else None
        code = run_window(url, icon, on_shown=lambda: splash(None))
        server.should_exit = True
        thread.join(5)
        return code
    print("Close this window to stop it.")
    if args.browser:
        splash("Opening URDF2DT in your browser…  (3 of 3)")
        webbrowser.open(url)
        time.sleep(1.5)  # keep the screen up until the browser window has appeared
    splash(None)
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
