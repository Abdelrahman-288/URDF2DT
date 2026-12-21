"""Inverse kinematics (phase 2 step 1) and the batched kinematics it uses.

Tolerances are stated per test. Batched FK and Jacobian must equal the scalar code they mirror
at 1e-12 (absolute). A solved pose must reproduce the target at 1e-6 m and 1e-6 rad. The planar
2R arm is checked against its closed-form solution at 1e-7 rad.
"""

from __future__ import annotations

from math import acos, atan2, cos, pi, sin
from pathlib import Path

import numpy as np
import pytest

import urdf2dt
from urdf2dt.batch_kinematics import dh_fk_batch, dh_jacobian_batch
from urdf2dt.dh.types import DHModel, DHRow, JointType
from urdf2dt.ik import IKOptions, available_backends, get_backend
from urdf2dt.jacobian import geometric_jacobian
from urdf2dt.kinematics import dh_fk

ROOT = Path(__file__).resolve().parents[1]
ROBOTS = {
    "ur5": ROOT / "robots/ur5/ur5_serial.urdf",
    "scara": ROOT / "robots/scara/scara_rrpr.urdf",
    "panda_serial": ROOT / "robots/panda/panda_serial.urdf",
}
POSITION_TOL = 1e-6  # metres
ROTATION_TOL = 1e-6  # radians


@pytest.fixture(scope="module", params=sorted(ROBOTS))
def robot(request):
    return request.param, urdf2dt.open_robot(ROBOTS[request.param])


def _random_q(robot_obj, count: int, seed: int) -> np.ndarray:
    lower, upper = robot_obj.joint_limits
    rng = np.random.default_rng(seed)
    low = np.where(np.isfinite(lower), lower, -pi)
    high = np.where(np.isfinite(upper), upper, pi)
    return rng.uniform(low, high, size=(count, robot_obj.dof))


def _rotation_angle(a: np.ndarray, b: np.ndarray) -> float:
    relative = a[:3, :3].T @ b[:3, :3]
    return float(np.arccos(np.clip((np.trace(relative) - 1.0) / 2.0, -1.0, 1.0)))


def _planar_2r(length_1: float, length_2: float) -> DHModel:
    rows = (DHRow(length_1, 0.0, 0.0, 0.0, "shoulder"), DHRow(length_2, 0.0, 0.0, 0.0, "elbow"))
    return DHModel("planar_2r", rows, "test fixture")


def _planar_target(x: float, y: float) -> np.ndarray:
    pose = np.eye(4)
    pose[0, 3], pose[1, 3] = x, y
    return pose


def _planar_closed_form(length_1: float, length_2: float, x: float, y: float) -> list[tuple[float, float]]:
    """Both elbow solutions of a planar 2R arm for the tip position (x, y)."""
    cos_elbow = (x * x + y * y - length_1 ** 2 - length_2 ** 2) / (2 * length_1 * length_2)
    solutions = []
    for elbow in (acos(cos_elbow), -acos(cos_elbow)):
        shoulder = atan2(y, x) - atan2(length_2 * sin(elbow), length_1 + length_2 * cos(elbow))
        solutions.append((shoulder, elbow))
    return solutions


# --- batched kinematics equals the scalar code -------------------------------------------

def test_batched_fk_equals_scalar_dh_fk(robot) -> None:
    name, obj = robot
    batch = _random_q(obj, 20, seed=1)
    poses = dh_fk_batch(obj.model, batch)
    for index, q in enumerate(batch):
        assert np.allclose(poses[index], np.array(dh_fk(obj.model, q), dtype=float), rtol=0, atol=1e-12), name


def test_batched_jacobian_equals_scalar_geometric_jacobian(robot) -> None:
    name, obj = robot
    batch = _random_q(obj, 20, seed=2)
    jacobians = dh_jacobian_batch(obj.model, batch)
    for index, q in enumerate(batch):
        expected = np.array(geometric_jacobian(obj.model, q), dtype=float)
        assert np.allclose(jacobians[index], expected, rtol=0, atol=1e-12), name


def test_batched_kinematics_rejects_wrong_width_and_nonfinite_q() -> None:
    model = _planar_2r(1.0, 0.5)
    with pytest.raises(ValueError):
        dh_fk_batch(model, np.zeros((3, 3)))
    with pytest.raises(ValueError):
        dh_fk_batch(model, np.array([[0.0, np.nan]]))


# --- forward then inverse: the pose comes back -------------------------------------------

@pytest.mark.parametrize("seed", range(5))
@pytest.mark.benchmark
def test_fk_then_ik_returns_the_pose(robot, seed: int) -> None:
    name, obj = robot
    q_true = _random_q(obj, 1, seed=100 + seed)[0]
    target = obj.fk(q_true)
    result = obj.ik(target, seed=q_true)
    assert result.success, result.reason
    best = np.array(result.best)
    pose = obj.fk(best)
    assert np.linalg.norm(pose[:3, 3] - target[:3, 3]) <= POSITION_TOL, name
    assert _rotation_angle(pose, target) <= ROTATION_TOL, name


def test_solutions_are_within_limits_distinct_and_sorted_by_distance_from_seed() -> None:
    obj = urdf2dt.open_robot(ROBOTS["panda_serial"])  # 7 DOF: several solutions per pose
    lower, upper = obj.joint_limits
    q_true = _random_q(obj, 1, seed=7)[0]
    seed = np.clip(q_true + 0.2, lower, upper)
    result = obj.ik(obj.fk(q_true), seed=seed)
    assert result.success, result.reason
    solutions = np.array(result.solutions)
    assert np.all(solutions >= lower - 1e-12) and np.all(solutions <= upper + 1e-12)
    distances = np.array(result.distances)
    assert np.all(np.diff(distances) >= 0.0)
    assert np.allclose(distances, np.linalg.norm(solutions - seed, axis=1), rtol=0, atol=1e-9)
    for i in range(len(solutions)):
        for j in range(i + 1, len(solutions)):
            assert np.linalg.norm(solutions[i] - solutions[j]) > 1e-6
    for q in solutions:
        pose = obj.fk(q)
        assert np.linalg.norm(pose[:3, 3] - obj.fk(q_true)[:3, 3]) <= POSITION_TOL


def test_full_turn_twins_are_one_solution_at_the_turn_nearest_the_seed() -> None:
    # UR5 joints allow +-2 pi, so q and q + 2 pi are both legal but the same physical pose.
    obj = urdf2dt.open_robot(ROBOTS["ur5"])
    lower, upper = obj.joint_limits
    seed = np.array([-0.3, -1.2, 1.0, -0.5, 1.1, 0.4])
    result = obj.ik(obj.fk(np.array([0.3, -2.0, 1.5, -1.0, 1.5, 0.2])), seed=seed)
    assert result.success, result.reason
    solutions = np.array(result.solutions)
    on_circle = (solutions[:, None, :] - solutions[None, :, :] + pi) % (2 * pi) - pi
    pairs = np.linalg.norm(on_circle, axis=2) + np.eye(len(solutions))
    assert np.all(pairs > 1e-6), "two solutions differ only by full turns"
    assert np.all(np.abs(solutions - seed) <= pi + 1e-9), "a joint is a full turn away from the seed"
    assert np.all(solutions >= lower - 1e-12) and np.all(solutions <= upper + 1e-12)


def test_unreachable_target_returns_a_clear_failure_not_an_exception() -> None:
    obj = urdf2dt.open_robot(ROBOTS["ur5"])
    far = np.eye(4)
    far[0, 3] = 10.0  # 10 m away; the UR5 reach is about 0.9 m
    result = obj.ik(far)
    assert not result.success
    assert result.status == "unreachable"
    assert result.solutions == () and result.best is None
    assert result.position_error > 1.0  # closest attempt is still far away
    assert "no pose within tolerance" in result.reason


def test_target_validation_raises_value_error() -> None:
    obj = urdf2dt.open_robot(ROBOTS["ur5"])
    bad_rotation = np.eye(4)
    bad_rotation[0, 0] = 2.0
    with pytest.raises(ValueError):
        obj.ik(bad_rotation)
    with pytest.raises(ValueError):
        obj.ik(np.eye(3))
    with pytest.raises(ValueError):
        obj.ik(np.eye(4), seed=[0.0, 0.0])


def test_same_options_give_the_same_result() -> None:
    obj = urdf2dt.open_robot(ROBOTS["panda_serial"])
    target = obj.fk(_random_q(obj, 1, seed=11)[0])
    first = obj.ik(target, options=IKOptions(seed=3))
    second = obj.ik(target, options=IKOptions(seed=3))
    assert first == second


def test_joint_limits_property_reports_bounds_for_every_coordinate() -> None:
    obj = urdf2dt.open_robot(ROBOTS["ur5"])
    lower, upper = obj.joint_limits
    movable = [joint for joint in obj.chain.joints if joint.limit is not None]
    assert lower.shape == upper.shape == (obj.dof,)
    assert np.array_equal(lower, [joint.limit.lower for joint in movable])
    assert np.array_equal(upper, [joint.limit.upper for joint in movable])


# --- closed form: planar 2R arm ----------------------------------------------------------

LENGTH_1, LENGTH_2 = 1.0, 0.7
TARGET_XY = (1.2, 0.5)


@pytest.mark.benchmark
def test_planar_2r_matches_closed_form_both_elbows() -> None:
    model = _planar_2r(LENGTH_1, LENGTH_2)
    expected = _planar_closed_form(LENGTH_1, LENGTH_2, *TARGET_XY)
    result = get_backend("numeric").solve(
        model, np.full(2, -np.inf), np.full(2, np.inf), _planar_target(*TARGET_XY), None,
        IKOptions(position_only=True))
    assert result.success, result.reason
    assert len(result.solutions) == 2
    found = np.array(result.solutions)
    for solution in expected:
        assert np.min(np.linalg.norm(found - np.array(solution), axis=1)) <= 1e-7


@pytest.mark.benchmark
def test_planar_2r_seed_ranks_the_nearer_elbow_first() -> None:
    model = _planar_2r(LENGTH_1, LENGTH_2)
    expected = _planar_closed_form(LENGTH_1, LENGTH_2, *TARGET_XY)
    seed = expected[1]  # the elbow-down solution
    result = get_backend("numeric").solve(
        model, np.full(2, -np.inf), np.full(2, np.inf), _planar_target(*TARGET_XY), np.array(seed),
        IKOptions(position_only=True))
    assert np.allclose(result.best, seed, rtol=0, atol=1e-7)


@pytest.mark.benchmark
def test_planar_2r_joint_limit_removes_the_excluded_elbow() -> None:
    model = _planar_2r(LENGTH_1, LENGTH_2)
    expected = _planar_closed_form(LENGTH_1, LENGTH_2, *TARGET_XY)
    lower = np.array([-np.inf, 0.0])  # elbow must be non-negative: only the elbow-up solution
    upper = np.array([np.inf, pi])
    result = get_backend("numeric").solve(
        model, lower, upper, _planar_target(*TARGET_XY), None, IKOptions(position_only=True))
    assert result.success, result.reason
    assert len(result.solutions) == 1
    assert np.allclose(result.best, expected[0], rtol=0, atol=1e-7)


@pytest.mark.benchmark
def test_planar_2r_outside_reach_is_unreachable() -> None:
    model = _planar_2r(LENGTH_1, LENGTH_2)
    result = get_backend("numeric").solve(
        model, np.full(2, -np.inf), np.full(2, np.inf), _planar_target(2.0, 0.0), None,
        IKOptions(position_only=True))
    assert result.status == "unreachable"
    assert result.position_error == pytest.approx(2.0 - (LENGTH_1 + LENGTH_2), abs=1e-6)


def test_registry_lists_numeric_and_refuses_unknown_names() -> None:
    assert "numeric" in available_backends()
    with pytest.raises(ValueError, match="unknown IK backend"):
        get_backend("no_such_backend")


def test_options_reject_invalid_values() -> None:
    with pytest.raises(ValueError):
        IKOptions(restarts=0)
    with pytest.raises(ValueError):
        IKOptions(position_tolerance=0.0)


def test_unlimited_prismatic_joint_is_not_wrapped_like_an_angle() -> None:
    # A slide along z with no limits: 5 m must come back as 5 m, not 5 - 2*pi.
    model = DHModel("slide", (DHRow(0.0, 0.0, 0.0, 0.0, "slide", JointType.PRISMATIC),), "test fixture")
    target = np.eye(4)
    target[2, 3] = 5.0
    result = get_backend("numeric").solve(
        model, np.full(1, -np.inf), np.full(1, np.inf), target, np.array([4.0]),
        IKOptions(position_only=True))
    assert result.success, result.reason
    assert abs(result.best[0] - 5.0) <= 1e-9
