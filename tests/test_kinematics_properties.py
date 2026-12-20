"""Independent property checks (plan 4f.3) on the three reference robots.

FK then IK returning the pose is tested in ``test_inverse_kinematics.py``; the closed-form
planar 2R check is there too. This file covers:

- The geometric Jacobian equals central finite differences of ``fk_urdf`` (step 1e-6 rad or m,
  absolute tolerance 1e-7 per entry). Central differences have truncation error near 1e-12 and
  rounding error near 1e-10 at this step, so 1e-7 leaves a wide margin.
- The Standard-DH forward kinematics equals the URDF joint-origin forward kinematics at random
  configurations (absolute tolerance 1e-9 on every entry of the 4x4 pose).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import urdf2dt

ROOT = Path(__file__).resolve().parents[1]
ROBOTS = {
    "ur5": ROOT / "robots/ur5/ur5_serial.urdf",
    "scara": ROOT / "robots/scara/scara_rrpr.urdf",
    "panda_serial": ROOT / "robots/panda/panda_serial.urdf",
}
FD_STEP = 1e-6
FD_TOLERANCE = 1e-7
POSE_TOLERANCE = 1e-9
pytestmark = pytest.mark.benchmark



@pytest.fixture(scope="module", params=sorted(ROBOTS))
def robot(request):
    return request.param, urdf2dt.open_robot(ROBOTS[request.param])


def _random_q(robot_obj, count: int, seed: int) -> np.ndarray:
    lower, upper = robot_obj.joint_limits
    rng = np.random.default_rng(seed)
    low = np.where(np.isfinite(lower), lower, -np.pi)
    high = np.where(np.isfinite(upper), upper, np.pi)
    return rng.uniform(low, high, size=(count, robot_obj.dof))


def _finite_difference_jacobian(robot_obj, q: np.ndarray) -> np.ndarray:
    """6 x n geometric Jacobian of the URDF tip by central differences; linear rows first."""
    pose = robot_obj.fk_urdf(q)
    rotation = pose[:3, :3]
    jacobian = np.zeros((6, q.size))
    for index in range(q.size):
        step = np.zeros(q.size)
        step[index] = FD_STEP
        plus = robot_obj.fk_urdf(q + step)
        minus = robot_obj.fk_urdf(q - step)
        jacobian[:3, index] = (plus[:3, 3] - minus[:3, 3]) / (2 * FD_STEP)
        skew = ((plus[:3, :3] - minus[:3, :3]) / (2 * FD_STEP)) @ rotation.T
        jacobian[3:, index] = [(skew[2, 1] - skew[1, 2]) / 2, (skew[0, 2] - skew[2, 0]) / 2,
                               (skew[1, 0] - skew[0, 1]) / 2]
    return jacobian


@pytest.mark.parametrize("seed", range(4))
def test_jacobian_matches_central_differences_of_urdf_fk(robot, seed: int) -> None:
    name, obj = robot
    q = _random_q(obj, 1, seed=500 + seed)[0]
    numeric = _finite_difference_jacobian(obj, q)
    assert np.allclose(obj.jacobian(q), numeric, rtol=0.0, atol=FD_TOLERANCE), name


def test_dh_fk_equals_urdf_fk_at_random_configurations(robot) -> None:
    name, obj = robot
    for q in _random_q(obj, 30, seed=900):
        assert np.allclose(obj.fk(q), obj.fk_urdf(q), rtol=0.0, atol=POSE_TOLERANCE), name
