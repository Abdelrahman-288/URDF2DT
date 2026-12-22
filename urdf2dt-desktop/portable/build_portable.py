"""Build the app for this computer: the screens, then the PyInstaller folder dist/URDF2DT/ (and URDF2DT.app on a Mac).

    python urdf2dt-desktop/portable/build_portable.py            (from the repository root)
    python urdf2dt-desktop/portable/build_portable.py --skip-web  (the screens are already built)

Needs Node.js with npm (for the screens) and PyInstaller in the Python that runs this script
(locked in requirements/py312-full.lock.txt). make_installers.py turns the folder into setup files.
"""

from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "urdf2dt-desktop" / "portable" / "urdf2dt_portable.spec"
DIST = ROOT / "dist"
APP = "URDF2DT"


def app_version() -> str:
    sys.path.insert(0, str(ROOT / "urdf2dt-core"))
    from urdf2dt.version import APP_VERSION

    return APP_VERSION


def platform_tag() -> str:
    """Names as used in the release files: windows-x64, macos-arm64, linux-x64 and so on."""
    machine = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "arm64": "arm64", "aarch64": "arm64"}.get(machine, machine)
    system = {"Windows": "windows", "Darwin": "macos", "Linux": "linux"}.get(platform.system(), platform.system().lower())
    return f"{system}-{arch}"


def run(command: list[str], cwd: Path = ROOT) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True, shell=False)


def build_web() -> None:
    npm = shutil.which("npm")
    if npm is None:
        raise SystemExit("npm was not found on PATH. Install Node.js 20 or later, or pass --skip-web.")
    web = ROOT / "urdf2dt-web"
    if not (web / "node_modules").is_dir():
        run([npm, "ci"], cwd=web)
    run([npm, "run", "build"], cwd=web)


def build_folder() -> Path:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        raise SystemExit("PyInstaller is not installed in this environment. Install the locked version first (BUILD.md).")
    run([sys.executable, "-m", "PyInstaller", str(SPEC), "--noconfirm",
         "--distpath", str(DIST), "--workpath", str(ROOT / "build" / "portable")])
    folder = DIST / APP
    if not (folder / f"{APP}.exe").exists() and not (folder / APP).exists():
        raise SystemExit(f"PyInstaller did not produce {folder}")
    return folder


def zip_folder(folder: Path, archive: Path) -> None:
    if archive.exists():
        archive.unlink()  # a rebuilt zip replaces the previous build of the same name (generated, not user data)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                zf.write(path, arcname=f"{APP}/{path.relative_to(folder).as_posix()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the URDF2DT app folder")
    parser.add_argument("--skip-web", action="store_true", help="do not run the web build")
    args = parser.parse_args()

    if not args.skip_web:
        build_web()
    print(f"folder: {build_folder()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
