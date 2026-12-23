"""The real desktop window: Browse, drag a joint, Undo, Solve, make a report and Save it."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not (ROOT / "urdf2dt-web/dist/index.html").is_file(), reason="the screens are not built (npm run build)")
def test_browse_drag_solve_and_save_in_the_real_window(tmp_path):
    pytest.importorskip("PySide6.QtWebEngineWidgets", exc_type=ImportError)
    robot = ROOT / "robots/franka_panda/panda.urdf"
    env = {**os.environ, "PYTHONUTF8": "1"}
    done = subprocess.run([sys.executable, str(ROOT / "tests/window_driver.py"), str(robot), str(tmp_path)],
                          capture_output=True, text=True, encoding="utf-8", timeout=240, env=env)
    lines = [line for line in done.stdout.splitlines() if line.startswith("SEEN ")]
    assert lines, "\n".join(t for t in (done.stdout + done.stderr).splitlines() if "texture" not in t and "pixmap" not in t)[-3000:]
    seen = json.loads(lines[0][5:])
    assert seen["tip"] == "end_effector_frame"  # Browse opened the file the dialog returned, at the arm's end
    assert seen["dh_whole"] == [True, True]  # at 4 and at 12 decimals nothing is cut off
    assert seen["obstacle"]
    assert seen["dragged"][0] != seen["dragged"][1] and seen["undone"] == seen["dragged"][0]
    assert seen["note"] == "Check joint 4" and " s" in seen["motion"] and seen["checks"]
    assert "solution" in seen["ik"]
    assert seen["saved_bytes"] > 1000
    assert seen["remembers"] and seen["recent"] > 0
    assert not seen["port_open"]
