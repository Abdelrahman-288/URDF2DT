"""Manipulability, condition number and singularity (phase 2 step 2).

Tolerances are stated per test. The planar 2R arm has closed-form Yoshikawa measure
l1 * sqrt(1 + (l2 sin q2)^2) (for 6 x 2 Jacobians), checked at 1e-9 relative. The batched and
single-pose measures must agree at 1e-12.
"""

from __future__ import annotations

from math import sqrt
from pathlib import Path

import numpy as np
import pytest

import urdf2dt
from urdf2dt.analysis.manipulability import SINGULAR_THRESHOLD, manipulability, manipulability_batch
from urdf2dt.batch_kinematics import dh_jacobian_batch
from urdf2dt.dh.types import DHModel, DHRow

ROOT = Path(__file__).resolve().parents[1]
UR5 = ROOT / "robots/ur5/ur5_serial.urdf"
SCARA = ROOT / "robots/scara/scara_rrpr.urdf"


def _planar_2r(length_1: float, length_2: float) -> DHModel:
    rows = (DHRow(length_1, 0.0, 0.0, 0.0, "shoulder"), DHRow(length_2, 0.0, 0.0, 0.0, "elbow"))
    return DHModel("planar_2r", rows, "test fixture")


@pytest.mark.benchmark
def test_yoshikawa_equals_sqrt_det_jjt_for_six_joint_arm() -> None:
    robot = urdf2dt.open_robot(UR5)
    rng = np.random.default_rng(0)
    for q in rng.uniform(-1.5, 1.5, size=(10, robot.dof)):
        jacobian = robot.jacobian(q)
        expected = sqrt(np.linalg.det(jacobian @ jacobian.T))
        assert robot.manipulability(q).yoshikawa == pytest.approx(expected, rel=1e-9)


def test_yoshikawa_fewer_joints_equals_sqrt_det_jtj() -> None:
    robot = urdf2dt.open_robot(SCARA)  # 4 joints, 6 task dimensions
    q = [0.2, -0.1, 0.05, 0.3]
    jacobian = robot.jacobian(q)
    expected = sqrt(np.linalg.det(jacobian.T @ jacobian))
    assert robot.manipulability(q).yoshikawa == pytest.approx(expected, rel=1e-9)


@pytest.mark.parametrize("q2", [0.1, 0.5, 1.2, 2.0, 2.9])
@pytest.mark.benchmark
def test_planar_2r_closed_form_yoshikawa(q2: float) -> None:
    # det(J^T J) = l1^2 (1 + l2^2 sin^2 q2) for a planar 2R arm with the 6-row Jacobian.
    length_1, length_2 = 1.0, 0.7
    model = _planar_2r(length_1, length_2)
    from urdf2dt.jacobian import geometric_jacobian

    jacobian = np.array(geometric_jacobian(model, [0.3, q2]), dtype=float)
    expected = length_1 * sqrt(1.0 + (length_2 * np.sin(q2)) ** 2)
    assert manipulability(jacobian).yoshikawa == pytest.approx(expected, rel=1e-9)


def test_condition_number_and_smallest_singular_value_are_consistent() -> None:
    robot = urdf2dt.open_robot(UR5)
    measure = robot.manipulability([0.1, -0.7, 0.9, -0.4, 0.6, 0.2])
    sigma = np.linalg.svd(robot.jacobian([0.1, -0.7, 0.9, -0.4, 0.6, 0.2]), compute_uv=False)
    assert measure.smallest_singular_value == pytest.approx(sigma[-1], rel=1e-12)
    assert measure.condition_number == pytest.approx(sigma[0] / sigma[-1], rel=1e-12)
    assert measure.condition_number >= 1.0


def test_wrist_singularity_is_flagged_and_generic_pose_is_not() -> None:
    robot = urdf2dt.open_robot(UR5)
    generic = robot.manipulability([0.1, -0.7, 0.9, -0.4, 0.6, 0.2])
    wrist = robot.manipulability([0.1, -0.7, 0.9, -0.4, 0.0, 0.2])  # wrist-2 at zero: axes 4 and 6 align
    assert not generic.singular and generic.smallest_singular_value > SINGULAR_THRESHOLD
    assert wrist.singular and wrist.smallest_singular_value < SINGULAR_THRESHOLD
    assert wrist.condition_number > 1e6
    assert wrist.threshold == SINGULAR_THRESHOLD


def test_batch_measures_equal_single_pose_measures() -> None:
    robot = urdf2dt.open_robot(UR5)
    rng = np.random.default_rng(3)
    batch = rng.uniform(-2.0, 2.0, size=(25, robot.dof))
    yoshikawa, condition, smallest, singular = manipulability_batch(dh_jacobian_batch(robot.model, batch))
    for index, q in enumerate(batch):
        single = robot.manipulability(q)
        assert yoshikawa[index] == pytest.approx(single.yoshikawa, rel=1e-12)
        assert smallest[index] == pytest.approx(single.smallest_singular_value, rel=1e-12, abs=1e-15)
        assert bool(singular[index]) == single.singular


def test_rejects_jacobian_with_wrong_row_count() -> None:
    with pytest.raises(ValueError):
        manipulability(np.zeros((3, 2)))
