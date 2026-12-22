"""Start the URDF2DT desktop app: the robot engine and its window, in one process.

Used from source (``python urdf2dt-desktop/portable/launcher.py [robot.urdf]``) and as the entry point of
the packaged app (``build_portable.py``). It opens no network port. Close the window to stop it.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="URDF2DT desktop app")
    parser.add_argument("robot", nargs="?", default=None, help="a .urdf or .xacro file to open")
    parser.add_argument("--web-dist", type=Path, default=None, help="built screens (default: the bundled ones)")
    parser.add_argument("--self-test", type=Path, default=None, metavar="FILE",
                        help="open the sample arm, write the result to FILE and exit (used by the release build)")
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
        print(f"The screens are missing from {web}. Build them first (see BUILD.md).", file=sys.stderr)
        return 1

    if not getattr(sys, "frozen", False):  # from source: the packages are in the repository, not installed
        sys.path[:0] = [str(root / "urdf2dt-core"), str(root / "urdf2dt-api")]
    splash("Loading the robot engine…  (1 of 2)")
    from urdf2dt_api.app import create_app

    engine = create_app(web)
    splash("Opening the URDF2DT window…  (2 of 2)")
    from app_window import run_window

    icon = root / "urdf2dt.ico" if getattr(sys, "frozen", False) else None
    robot = None if args.robot is None else str(Path(args.robot).resolve())
    return run_window(engine, icon, on_shown=lambda: splash(None), robot=robot, self_test=args.self_test)


if __name__ == "__main__":
    sys.exit(main())
