"""The portable app's launcher and build helpers (plan phase 6). PyInstaller itself is not run here."""

from __future__ import annotations

import hashlib
import importlib.util
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTABLE = ROOT / "urdf2dt-desktop" / "portable"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_build_helpers_zip_and_checksum_round_trip(tmp_path):
    build = _load("build_portable", PORTABLE / "build_portable.py")
    folder = tmp_path / "URDF2DT"
    (folder / "_internal").mkdir(parents=True)
    (folder / "URDF2DT.exe").write_bytes(b"exe")
    (folder / "_internal" / "data.bin").write_bytes(b"data" * 100)
    archive = tmp_path / "out.zip"
    build.zip_folder(folder, archive)
    with zipfile.ZipFile(archive) as zf:
        assert sorted(zf.namelist()) == ["URDF2DT/URDF2DT.exe", "URDF2DT/_internal/data.bin"]
    assert build.sha256(archive) == hashlib.sha256(archive.read_bytes()).hexdigest()
    # a rebuilt zip replaces the old one
    build.zip_folder(folder, archive)
    assert len(zipfile.ZipFile(archive).namelist()) == 2


def test_platform_tag_and_version_are_plain():
    build = _load("build_portable_tag", PORTABLE / "build_portable.py")
    tag = build.platform_tag()
    assert tag.count("-") == 1 and tag == tag.lower()
    assert build.app_version() == "1.0.0-dev"
