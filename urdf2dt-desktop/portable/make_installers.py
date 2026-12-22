"""Turn the built app folder (dist/URDF2DT) into the setup files people download.

    python urdf2dt-desktop/portable/make_installers.py      (after build_portable.py, on the target system)

Windows: a setup program (needs Inno Setup 6) and a zip. macOS: a .dmg. Linux: a .deb and a .tar.gz.
The names carry no version, so the download page can always link to the newest release.
None of them is signed.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tarfile
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_portable import APP, DIST, ROOT, app_version, platform_tag, zip_folder  # noqa: E402
from splash_image import draw_icon  # noqa: E402

OUT = DIST / "installers"
WORK = ROOT / "build" / "installers"
ABOUT = "Robot kinematics, dynamics and simulation from URDF files"

# Ubuntu 24.04 and later stop Qt's page sandbox unless a profile allows it (Chrome ships the same kind of file).
APPARMOR = """abi <abi/4.0>,
include <tunables/global>
profile urdf2dt /opt/urdf2dt/** flags=(unconfined) {
  userns,
}
"""
POSTINST = f"""#!/bin/sh
set -e
if [ -e /etc/apparmor.d/abi/4.0 ]; then
  cat > /etc/apparmor.d/urdf2dt <<'PROFILE'
{APPARMOR}PROFILE
  apparmor_parser -r /etc/apparmor.d/urdf2dt 2>/dev/null || true
fi
update-mime-database /usr/share/mime 2>/dev/null || true
update-desktop-database /usr/share/applications 2>/dev/null || true
"""
PRERM = """#!/bin/sh
set -e
if [ "$1" = remove ] && [ -e /etc/apparmor.d/urdf2dt ]; then
  apparmor_parser -R /etc/apparmor.d/urdf2dt 2>/dev/null || true
  rm -f /etc/apparmor.d/urdf2dt
fi
"""
DEPENDS = ("libc6, libstdc++6, libgcc-s1, libexpat1, libegl1, libgl1, libopengl0, libnss3, libxcb-cursor0, libxkbcommon-x11-0, libxcomposite1, libxdamage1, "
           "libxrandr2, libxtst6, libxkbfile1, libgbm1, libdrm2, libwayland-client0, "
           "libwayland-server0, libwayland-cursor0, libwayland-egl1, libasound2t64 | libasound2, shared-mime-info, desktop-file-utils")
DESKTOP = f"""[Desktop Entry]
Type=Application
Name=URDF2DT
Comment={ABOUT}
Exec=/usr/bin/urdf2dt %f
Icon=urdf2dt
Categories=Science;Engineering;
MimeType=application/x-urdf+xml;
"""
MIME = """<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-urdf+xml">
    <comment>Robot description</comment>
    <sub-class-of type="application/xml"/>
    <glob pattern="*.urdf"/><glob pattern="*.xacro"/>
  </mime-type>
</mime-info>
"""


def run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, check=True)


def windows(folder: Path, name: str) -> None:
    compiler = shutil.which("ISCC") or next(
        (str(p) for v in ("ProgramFiles(x86)", "ProgramFiles") if (p := Path(os.environ.get(v, "")) / "Inno Setup 6/ISCC.exe").is_file()), None)
    if compiler is None:
        raise SystemExit("Inno Setup 6 was not found (https://jrsoftware.org/isinfo.php).")
    icon = draw_icon(WORK / "urdf2dt.ico")
    run([compiler, "/Qp", f"/DAppVersion={app_version()}", f"/DRoot={ROOT}", f"/DIcon={icon}", f"/DFolder={folder}",
         f"/DOut={OUT}", f"/DOutName={name}-setup", str(Path(__file__).with_name("setup.iss"))])
    zip_folder(folder, OUT / f"{name}-portable.zip")


def macos(folder: Path, name: str) -> None:
    stage = WORK / "dmg"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    run(["ditto", str(folder.with_suffix(".app")), str(stage / f"{APP}.app")])  # ditto keeps links and signatures
    (stage / "Applications").symlink_to("/Applications")
    run(["hdiutil", "create", "-volname", APP, "-srcfolder", str(stage), "-format", "UDZO", "-ov", str(OUT / f"{name}.dmg")])


def deb_tree(folder: Path, stage: Path) -> None:
    """The files of the .deb: the app in /opt, a command, a menu entry, the .urdf file type and an icon."""
    shutil.copytree(folder, stage / "opt/urdf2dt", symlinks=True)
    size = sum(p.stat().st_size for p in (stage / "opt").rglob("*") if p.is_file() and not p.is_symlink()) // 1024
    control = textwrap.dedent(f"""\
        Package: urdf2dt
        Version: {app_version()}
        Architecture: {"arm64" if platform_tag().endswith("arm64") else "amd64"}
        Maintainer: URDF2DT project <Abdelrahman-288@users.noreply.github.com>
        Installed-Size: {size}
        Depends: {DEPENDS}
        Section: science
        Priority: optional
        Homepage: https://github.com/Abdelrahman-288/URDF2DT
        Description: {ABOUT}
        """)
    for path, text, mode in (("DEBIAN/control", control, 0o644), ("DEBIAN/postinst", POSTINST, 0o755), ("DEBIAN/prerm", PRERM, 0o755),
                             ("usr/share/applications/urdf2dt.desktop", DESKTOP, 0o644), ("usr/share/mime/packages/urdf2dt.xml", MIME, 0o644)):
        target = stage / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        target.chmod(mode)
    draw_icon(stage / "usr/share/icons/hicolor/256x256/apps/urdf2dt.png")


def linux(folder: Path, name: str) -> None:
    stage = WORK / "deb"
    shutil.rmtree(stage, ignore_errors=True)
    deb_tree(folder, stage)
    (stage / "usr/bin").mkdir(parents=True)
    (stage / "usr/bin/urdf2dt").symlink_to("/opt/urdf2dt/URDF2DT")
    run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(stage), str(OUT / f"{name}.deb")])
    with tarfile.open(OUT / f"{name}.tar.gz", "w:gz") as archive:
        archive.add(folder, arcname=APP)


def main() -> int:
    folder = DIST / APP
    if not folder.is_dir():
        raise SystemExit(f"{folder} is missing: run build_portable.py first.")
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"{APP}-{platform_tag()}"
    {"Windows": windows, "Darwin": macos, "Linux": linux}[platform.system()](folder, name)
    for path in sorted(OUT.iterdir()):
        print(f"{path.name}  {path.stat().st_size / 1e6:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
