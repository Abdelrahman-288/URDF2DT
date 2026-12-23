"""Runs the exported MATLAB and Python scripts in Peter Corke's toolboxes and compares the tool pose (used by CI).

    python scripts/check_exports.py write FOLDER     with URDF2DT installed: the scripts, and the poses they must give
    python scripts/check_exports.py python FOLDER    with roboticstoolbox-python installed (it needs an older numpy)
    check_exports.m in FOLDER does the same in MATLAB
"""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")]
ROBOTS = {"ur5": "robots/ur5/ur5_serial.urdf", "panda": "robots/franka_panda/panda.urdf#panda_link8", "scara": "robots/curated/scara/scara_rrpr.urdf"}
MATLAB = """expected = jsondecode(fileread('expected.json'));
names = fieldnames(expected);
for k = 1:numel(names)
    clear robot
    run([names{k} '_dh.m']);
    poses = expected.(names{k});
    worst = 0;
    for i = 1:numel(poses)
        T = robot.fkine(poses(i).q(:)');
        if isa(T, 'SE3'), T = T.T; end
        worst = max(worst, max(max(abs(T - poses(i).pose))));
    end
    fprintf('%s: %d poses, largest difference %.1e\\n', names{k}, numel(poses), worst);
    assert(worst < 1e-9);
end
"""


def write(folder: Path) -> None:
    from urdf2dt.api import open_robot
    from urdf2dt_api.motion_routes import _matlab_script, _python_script

    expected = {}
    for name, file in ROBOTS.items():
        path, _, tip = file.partition("#")
        robot = open_robot(ROOT / path, tip=tip or None)
        lower, upper = (np.clip(limit, -3, 3) for limit in robot.joint_limits)
        poses = np.random.default_rng(0).uniform(lower, upper, (20, robot.dof))
        expected[name] = [{"q": q.tolist(), "pose": robot.fk(q).tolist()} for q in poses]
        for script in (_matlab_script, _python_script):
            ending, text = script(robot)
            (folder / f"{name}{ending}").write_text(text, encoding="utf-8")
    (folder / "expected.json").write_text(json.dumps(expected), encoding="utf-8")
    (folder / "check_exports.m").write_text(MATLAB, encoding="utf-8")


def check(folder: Path) -> None:
    for name, poses in json.loads((folder / "expected.json").read_text(encoding="utf-8")).items():
        robot = runpy.run_path(str(folder / f"{name}_dh.py"))["robot"]
        worst = max(float(np.abs(robot.fkine(p["q"]).A - p["pose"]).max()) for p in poses)
        print(f"{name}: {len(poses)} poses, largest difference {worst:.1e}")
        assert worst < 1e-9


if __name__ == "__main__":
    target = Path(sys.argv[2])
    target.mkdir(parents=True, exist_ok=True)
    {"write": write, "python": check}[sys.argv[1]](target)
