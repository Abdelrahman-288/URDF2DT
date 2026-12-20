"""Planar two-link arm: our RNEA against the textbook closed form (benchmark group).

Closed form (Spong, Hutchinson and Vidyasagar, Robot Modeling and Control, 2006, two-link
planar arm example in the Lagrangian dynamics chapter; section number not checked offline):
    a1 = m1 lc1^2 + m2 l1^2 + I1,  a2 = m2 lc2^2 + I2,  a3 = m2 l1 lc2
    M = [[a1 + a2 + 2 a3 cos q2,  a2 + a3 cos q2], [a2 + a3 cos q2,  a2]]
    C = [[-a3 sin q2 qd2, -a3 sin q2 (qd1 + qd2)], [a3 sin q2 qd1, 0]]
    g = [(m1 lc1 + m2 l1) g cos q1 + m2 lc2 g cos(q1 + q2), m2 lc2 g cos(q1 + q2)]
Joint axes are -y so that the arm rises with positive q and gravity (-z) gives Spong's signs.
Tolerance: 1e-10 (absolute, N m) for every torque.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from urdf2dt import open_robot

pytestmark = pytest.mark.benchmark

M1, M2 = 2.0, 1.5
L1, L2 = 0.4, 0.3
LC1, LC2 = 0.2, 0.12
I1, I2 = 0.05, 0.02
G = 9.81


def _urdf(path, m1=M1, m2=M2, i1=I1, i2=I2) -> str:
    text = f"""<?xml version="1.0"?>
<robot name="planar2r">
  <link name="base"/>
  <link name="link1">
    <inertial>
      <origin xyz="{LC1} 0 0" rpy="0 0 0"/>
      <mass value="{m1}"/>
      <inertia ixx="0.03" ixy="0" ixz="0" iyy="{i1}" iyz="0" izz="0.04"/>
    </inertial>
  </link>
  <link name="link2">
    <inertial>
      <origin xyz="{LC2} 0 0" rpy="0 0 0"/>
      <mass value="{m2}"/>
      <inertia ixx="0.01" ixy="0" ixz="0" iyy="{i2}" iyz="0" izz="0.015"/>
    </inertial>
  </link>
  <joint name="j1" type="revolute">
    <parent link="base"/><child link="link1"/>
    <origin xyz="0 0 0" rpy="0 0 0"/><axis xyz="0 -1 0"/>
    <limit lower="-3.14" upper="3.14" effort="100" velocity="10"/>
  </joint>
  <joint name="j2" type="revolute">
    <parent link="link1"/><child link="link2"/>
    <origin xyz="{L1} 0 0" rpy="0 0 0"/><axis xyz="0 -1 0"/>
    <limit lower="-3.14" upper="3.14" effort="100" velocity="10"/>
  </joint>
</robot>
"""
    path.write_text(text, encoding="utf-8")
    return str(path)


@pytest.fixture()
def arm(tmp_path):
    return open_robot(_urdf(tmp_path / "planar2r.urdf"))


def _closed_form(q, qd, m1=M1, m2=M2, i1=I1, i2=I2):
    q1, q2 = q
    qd1, qd2 = qd
    a1 = m1 * LC1**2 + m2 * L1**2 + i1
    a2 = m2 * LC2**2 + i2
    a3 = m2 * L1 * LC2
    c2, s2 = math.cos(q2), math.sin(q2)
    M = np.array([[a1 + a2 + 2 * a3 * c2, a2 + a3 * c2], [a2 + a3 * c2, a2]])
    C = np.array([[-a3 * s2 * qd2, -a3 * s2 * (qd1 + qd2)], [a3 * s2 * qd1, 0.0]])
    g = np.array([(m1 * LC1 + m2 * L1) * G * math.cos(q1) + m2 * LC2 * G * math.cos(q1 + q2),
                  m2 * LC2 * G * math.cos(q1 + q2)])
    return M, C, g


def _random_states(count=25, seed=7):
    rng = np.random.default_rng(seed)
    return [(rng.uniform(-math.pi, math.pi, 2), rng.uniform(-2, 2, 2), rng.uniform(-3, 3, 2))
            for _ in range(count)]


TOL = 1e-10


def test_mass_matrix_matches_closed_form(arm):
    for q, _, _ in _random_states():
        M, _, _ = _closed_form(q, (0, 0))
        assert np.max(np.abs(arm.mass_matrix(q) - M)) < TOL


def test_gravity_matches_closed_form(arm):
    for q, _, _ in _random_states():
        _, _, g = _closed_form(q, (0, 0))
        assert np.max(np.abs(arm.gravity(q) - g)) < TOL


def test_inverse_dynamics_matches_closed_form(arm):
    for q, qd, qdd in _random_states():
        M, C, g = _closed_form(q, qd)
        expected = M @ qdd + C @ qd + g
        assert np.max(np.abs(arm.inverse_dynamics(q, qd, qdd) - expected)) < TOL


def test_forward_dynamics_then_inverse_returns_tau(arm):
    for q, qd, tau in _random_states():
        qdd = arm.forward_dynamics(q, qd, tau)
        assert np.max(np.abs(arm.inverse_dynamics(q, qd, qdd) - tau)) < 1e-9


def test_invalid_inertia_is_reported_not_raised(tmp_path):
    robot = open_robot(_urdf(tmp_path / "bad.urdf", i2=0.0))
    codes = {issue.code for issue in robot.inertia_issues()}
    assert "inertia_not_positive_definite" in codes
    # Computation still returns finite numbers (the given data is used as is).
    assert np.all(np.isfinite(robot.mass_matrix([0.1, 0.2])))
