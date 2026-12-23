"""The portable app's launcher and build helpers (plan phase 6). PyInstaller itself is not run here."""

from __future__ import annotations

import importlib.util
import sys
import zipfile
from pathlib import Path

import pytest
from urdf2dt.version import APP_VERSION

ROOT = Path(__file__).resolve().parents[1]
PORTABLE = ROOT / "urdf2dt-desktop" / "portable"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_build_helpers_zip_round_trip(tmp_path):
    build = _load("build_portable", PORTABLE / "build_portable.py")
    folder = tmp_path / "URDF2DT"
    (folder / "_internal").mkdir(parents=True)
    (folder / "URDF2DT.exe").write_bytes(b"exe")
    (folder / "_internal" / "data.bin").write_bytes(b"data" * 100)
    archive = tmp_path / "out.zip"
    build.zip_folder(folder, archive)
    with zipfile.ZipFile(archive) as zf:
        assert sorted(zf.namelist()) == ["URDF2DT/URDF2DT.exe", "URDF2DT/_internal/data.bin"]
    # a rebuilt zip replaces the old one
    build.zip_folder(folder, archive)
    assert len(zipfile.ZipFile(archive).namelist()) == 2


def test_platform_tag_and_version_are_plain():
    build = _load("build_portable_tag", PORTABLE / "build_portable.py")
    tag = build.platform_tag()
    assert tag.count("-") == 1 and tag == tag.lower()
    assert build.app_version() == APP_VERSION


def test_deb_tree_has_the_command_menu_entry_and_file_type(tmp_path, monkeypatch):
    pytest.importorskip("PIL")
    monkeypatch.syspath_prepend(str(PORTABLE))
    make = _load("make_installers", PORTABLE / "make_installers.py")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "URDF2DT").write_bytes(b"x" * 4096)
    make.deb_tree(tmp_path / "app", tmp_path / "deb")
    control = (tmp_path / "deb/DEBIAN/control").read_text(encoding="utf-8")
    assert f"Version: {APP_VERSION}\n" in control and "Installed-Size: 4\n" in control and control.endswith("\n")
    assert not any(line.startswith(" ") for line in control.splitlines())
    assert "\r" not in (tmp_path / "deb/DEBIAN/postinst").read_bytes().decode()
    assert "MimeType=application/x-urdf+xml" in (tmp_path / "deb/usr/share/applications/urdf2dt.desktop").read_text(encoding="utf-8")
    assert (tmp_path / "deb/usr/share/icons/hicolor/256x256/apps/urdf2dt.png").is_file()
