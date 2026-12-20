"""The portable app's launcher and build helpers (plan phase 6). PyInstaller itself is not run here."""

from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PORTABLE = ROOT / "urdf2dt-desktop" / "portable"
WEB_DIST = ROOT / "urdf2dt-web" / "dist"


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


@pytest.mark.skipif(not (WEB_DIST / "index.html").is_file(), reason="the web UI is not built (npm run build)")
def test_launcher_serves_api_and_web_ui_without_a_browser():
    import os

    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")]))
    port = 8791
    process = subprocess.Popen([sys.executable, str(PORTABLE / "launcher.py"), "--no-browser", "--port", str(port)],
                               cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        deadline = time.monotonic() + 30
        health = None
        while time.monotonic() < deadline and health is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as reply:
                    health = reply.read().decode("utf-8")
            except OSError:
                time.sleep(0.3)
        assert health is not None and '"status":"ok"' in health
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as reply:
            assert "<html" in reply.read().decode("utf-8").lower()
    finally:
        process.terminate()
        process.wait(timeout=20)
