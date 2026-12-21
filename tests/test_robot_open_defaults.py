"""Opening real robot files without choosing a tip, and files whose axes are a rounding residue from parallel."""

from pathlib import Path

import numpy as np
import pytest

import urdf2dt
from urdf2dt.config import load_config
from urdf2dt.dh.dh_solver import DHSolverError, StandardDHSolver
from urdf2dt.parser.urdf_tree import load_tree

ROBOTS = Path(__file__).resolve().parents[1] / "robots"


@pytest.mark.parametrize(("file", "tip"), [
    ("franka_panda/panda.urdf", "end_effector_frame"),  # not a finger
    ("ur5/ur5_upstream.urdf", "tool0"),
])
def test_suggested_tip_is_the_arm_end(file, tip):
    assert urdf2dt.suggest_tip(load_tree(ROBOTS / file)) == tip


def test_rounded_axes_open_as_parallel_with_a_warning_and_match_the_urdf():
    path = ROBOTS / "kinova/kinova.urdf"
    robot = urdf2dt.open_robot(path, tip=urdf2dt.suggest_tip(load_tree(path)))
    assert any(w.code == "axes_treated_parallel" for w in robot.warnings)
    q = np.linspace(-0.5, 0.5, robot.dof)
    assert np.allclose(robot.fk(q), robot.fk_urdf(q), atol=1e-9)


def test_strict_solver_still_refuses_near_parallel_axes():
    path = ROBOTS / "kinova/kinova.urdf"
    robot = urdf2dt.open_robot(path, tip=urdf2dt.suggest_tip(load_tree(path)))
    with pytest.raises(DHSolverError):
        StandardDHSolver().solve(robot.chain, load_config())
