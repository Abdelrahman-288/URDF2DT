"""Dynamics validation on UR5 and Panda (benchmark group).

Reference data
- Panda: the inertial data in robots/panda/panda_serial.urdf (Franka's published URDF values).
- UR5: the URDF has no <inertial>. Masses and centres of mass come from the Universal Robots
  article "DH Parameters for calculations of kinematics and dynamics" (UR5 table: links 1-6 =
  3.7, 8.393, 2.33, 1.219, 1.219, 0.1879 kg). That article gives NO inertia tensor for UR5, so
  each link gets a stand-in inertia of a uniform solid sphere of radius 0.05 m (I = 0.4 m r^2).
  The UR5 checks therefore test the algorithms, not the UR5 physics; the stand-in is applied to
  both our code and MuJoCo.

Tolerances are stated per test. MuJoCo runs with armature, damping and friction at 0.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

from urdf2dt import open_robot
from urdf2dt.dynamics.serial import potential_energy, rnea

pytestmark = pytest.mark.benchmark

ROOT = Path(__file__).resolve().parents[1]
UR5_PUBLISHED = {  # link -> (mass kg, centre of mass in the link frame, m)
    "shoulder_link": (3.7, (0.0, -0.02561, 0.00193)),
    "upper_arm_link": (8.393, (0.2125, 0.0, 0.11336)),
    "forearm_link": (2.33, (0.15, 0.0, 0.0265)),
    "wrist_1_link": (1.219, (0.0, -0.0018, 0.01634)),
    "wrist_2_link": (1.219, (0.0, 0.0018, 0.01634)),
    "wrist_3_link": (0.1879, (0.0, 0.0, -0.001159)),
}
SPHERE_RADIUS = 0.05


def _ur5_with_inertials(tmp_path) -> str:
    text = (ROOT / "robots/ur5/ur5_serial.urdf").read_text(encoding="utf-8")
    for link, (mass, com) in UR5_PUBLISHED.items():
        inertia = 0.4 * mass * SPHERE_RADIUS**2
        block = (f'<link name="{link}"><inertial><origin xyz="{com[0]} {com[1]} {com[2]}" rpy="0 0 0"/>'
                 f'<mass value="{mass}"/><inertia ixx="{inertia}" ixy="0" ixz="0" iyy="{inertia}" '
                 f'iyz="0" izz="{inertia}"/></inertial></link>')
        text, count = re.subn(rf'<link name="{link}"\s*/>', block, text)
        assert count == 1, link
    path = tmp_path / "ur5_inertial.urdf"
    path.write_text(text, encoding="utf-8")
    return str(path)


@pytest.fixture(scope="module")
def ur5(tmp_path_factory):
    return open_robot(_ur5_with_inertials(tmp_path_factory.mktemp("ur5")))


@pytest.fixture(scope="module")
def panda():
    return open_robot(ROOT / "robots/panda/panda_serial.urdf")


ROBOTS = ["ur5", "panda"]


def _states(robot, count, seed):
    lower, upper = robot.joint_limits
    lower = np.where(np.isfinite(lower), lower, -np.pi)
    upper = np.where(np.isfinite(upper), upper, np.pi)
    rng = np.random.default_rng(seed)
    dof = robot.dof
    for _ in range(count):
        yield (rng.uniform(lower, upper), rng.uniform(-1.5, 1.5, dof), rng.uniform(-3, 3, dof))


@pytest.fixture(params=ROBOTS)
def robot(request, ur5, panda):
    return ur5 if request.param == "ur5" else panda


@pytest.fixture()
def engine(robot):
    mujoco_adapter = pytest.importorskip("urdf2dt.dynamics.mujoco_adapter")
    pytest.importorskip("mujoco")
    return mujoco_adapter.MuJoCoDynamics(robot)


def test_ur5_loads_published_masses(ur5):
    dyn = ur5._serial_dynamics()
    masses = {joint.child_link: m for joint, m in zip(ur5.chain.joints, dyn.masses)}
    for link, (mass, _) in UR5_PUBLISHED.items():
        assert masses[link] == pytest.approx(mass, abs=0)
    assert not [i for i in ur5.inertia_issues() if i.code != "inertial_missing"]


def test_numpy_rnea_matches_mujoco(robot, engine):
    """Inverse dynamics, mass matrix and gravity: absolute 1e-8 (N m, or kg m^2 for M)."""
    worst = 0.0
    for q, qd, qdd in _states(robot, 20, seed=11):
        worst = max(worst, np.max(np.abs(robot.inverse_dynamics(q, qd, qdd) - engine.inverse_dynamics(q, qd, qdd))))
        worst = max(worst, np.max(np.abs(robot.mass_matrix(q) - engine.mass_matrix(q))))
        worst = max(worst, np.max(np.abs(robot.gravity(q) - engine.gravity(q))))
    assert worst < 1e-8, f"largest difference {worst:.3e}"


def test_mass_matrix_symmetric_positive_definite(robot):
    for q, _, _ in _states(robot, 20, seed=5):
        M = robot.mass_matrix(q)
        assert np.max(np.abs(M - M.T)) <= 1e-12 * np.max(np.abs(M))
        assert np.linalg.eigvalsh((M + M.T) / 2).min() > 0


def test_vectorized_mass_matrix_equals_rnea_columns(robot):
    """The Jacobian form of M equals RNEA column by column (old reference), absolute 1e-12."""
    dyn = robot._serial_dynamics()
    zero = np.zeros(robot.dof)
    for q, _, _ in _states(robot, 20, seed=21):
        columns = [rnea(dyn, q, zero, np.eye(robot.dof)[i], gravity=False) for i in range(robot.dof)]
        assert np.max(np.abs(robot.mass_matrix(q) - np.column_stack(columns))) < 1e-12


def test_mdot_minus_two_c_is_skew_symmetric(robot):
    """Energy property. C is built from Christoffel symbols of M by central differences (h = 1e-6)."""
    h = 1e-6
    dof = robot.dof
    for q, qd, _ in _states(robot, 8, seed=3):
        dM = np.zeros((dof, dof, dof))  # dM[i] = dM/dq_i
        for i in range(dof):
            e = np.zeros(dof)
            e[i] = h
            dM[i] = (robot.mass_matrix(q + e) - robot.mass_matrix(q - e)) / (2 * h)
        C = np.zeros((dof, dof))
        for k in range(dof):
            for j in range(dof):
                C[k, j] = sum(0.5 * (dM[i][k, j] + dM[j][k, i] - dM[k][i, j]) * qd[i] for i in range(dof))
        Mdot = sum(dM[i] * qd[i] for i in range(dof))
        S = Mdot - 2 * C
        assert np.max(np.abs(S + S.T)) < 1e-6 * max(1.0, np.max(np.abs(Mdot)))
        # The Christoffel C times qd must equal the RNEA Coriolis term.
        assert np.max(np.abs(C @ qd - robot.inverse_dynamics(q, qd, np.zeros(dof))
                             + robot.gravity(q))) < 1e-6 * max(1.0, np.max(np.abs(C @ qd)))


def test_forward_then_inverse_returns_tau(robot):
    """Absolute 1e-9 N m."""
    for q, qd, tau in _states(robot, 20, seed=9):
        qdd = robot.forward_dynamics(q, qd, tau)
        assert np.max(np.abs(robot.inverse_dynamics(q, qd, qdd) - tau)) < 1e-9


def _energy(robot, dyn, q, qd):
    return 0.5 * qd @ robot.mass_matrix(q) @ qd + potential_energy(dyn, q)


def test_energy_conserved_without_torque_or_friction(panda):
    """Panda, RK4, dt = 1e-3 s, 2 s, no torque, no friction: relative drift of the total energy < 1e-6."""
    dyn = panda._serial_dynamics()
    q = np.array([0.3, -0.6, 0.2, -1.8, 0.4, 1.4, 0.6])
    qd = np.array([0.5, -0.3, 0.4, 0.2, -0.6, 0.3, 0.1])
    tau = np.zeros(panda.dof)
    dt, steps = 1e-3, 2000

    def deriv(q_, qd_):
        return qd_, panda.forward_dynamics(q_, qd_, tau)

    E0 = _energy(panda, dyn, q, qd)
    energies = [E0]
    for _ in range(steps):
        k1q, k1v = deriv(q, qd)
        k2q, k2v = deriv(q + dt / 2 * k1q, qd + dt / 2 * k1v)
        k3q, k3v = deriv(q + dt / 2 * k2q, qd + dt / 2 * k2v)
        k4q, k4v = deriv(q + dt * k3q, qd + dt * k3v)
        q = q + dt / 6 * (k1q + 2 * k2q + 2 * k3q + k4q)
        qd = qd + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        energies.append(_energy(panda, dyn, q, qd))
    drift = np.max(np.abs(np.array(energies) - E0)) / abs(E0)
    assert drift < 1e-6, f"relative energy drift {drift:.3e}"
