"""MuJoCo as an independent engine for the same dynamics quantities (plan section 3 adapter).

The serial chain of a ``Robot`` is written as MJCF (generated here, not by MuJoCo's URDF
compiler, so frames and inertia are exactly those of the tree). Gravity is -9.81 along -z of
the base frame, which is MuJoCo's world. Armature, damping, friction and joint limits are 0,
so MuJoCo's torques are the pure rigid-body terms that ``serial`` computes.

Requires the optional ``mujoco`` package; ``import mujoco`` happens only when this module
is used, so the core works without it.
"""

from __future__ import annotations

import numpy as np

from urdf2dt.dh.types import JointType
from urdf2dt.dynamics.serial import SerialDynamics

_GRAVITY = -9.81


def mjcf_for(robot) -> str:
    """MJCF text for the robot's serial chain (world = base frame, no geoms, no damping)."""
    dyn: SerialDynamics = robot._serial_dynamics()
    lines = ['<mujoco model="urdf2dt-chain">',
             '  <compiler angle="radian"/>',
             f'  <option gravity="0 0 {_GRAVITY}" integrator="RK4"/>',
             '  <worldbody>']
    depth = 2
    for i, joint in enumerate(robot.chain.joints):
        indent = "  " * depth
        pos, quat = _pose(joint.origin)
        lines.append(f'{indent}<body name="b{i}" pos="{_vec(pos)}" quat="{_vec(quat)}">')
        if joint.joint_type != JointType.FIXED:
            kind = "slide" if joint.joint_type == JointType.PRISMATIC else "hinge"
            lines.append(f'{indent}  <joint name="j{i}" type="{kind}" axis="{_vec(joint.axis)}"/>')
        mass = dyn.masses[i]
        if mass > 0:  # massless links carry no inertial element (MuJoCo rejects zero-mass inertials)
            inertia = dyn.inertias[i]
            full = [inertia[0, 0], inertia[1, 1], inertia[2, 2], inertia[0, 1], inertia[0, 2], inertia[1, 2]]
            lines.append(f'{indent}  <inertial pos="{_vec(dyn.coms[i])}" mass="{mass:.17g}" '
                         f'fullinertia="{_vec(full)}"/>')
        depth += 1
    lines.extend("  " * (k - 2) + "</body>" for k in range(depth - 1, 1, -1))
    lines.extend(["  </worldbody>", "</mujoco>"])
    return "\n".join(lines)


class MuJoCoDynamics:
    """Mass matrix, gravity, Coriolis and inverse dynamics from MuJoCo for one robot."""

    def __init__(self, robot):
        import mujoco  # type: ignore[import-untyped]  # optional dependency, imported here only

        self._mj = mujoco
        self.model = mujoco.MjModel.from_xml_string(mjcf_for(robot))
        self.data = mujoco.MjData(self.model)
        self.dof = self.model.nv
        self._dyn = robot._serial_dynamics()

    def _set(self, q, qd, qdd=None):
        self.data.qpos[:] = np.asarray(q, dtype=float)
        self.data.qvel[:] = np.asarray(qd, dtype=float)
        self.data.qacc[:] = 0.0 if qdd is None else np.asarray(qdd, dtype=float)

    def inverse_dynamics(self, q, qd, qdd) -> np.ndarray:
        self._set(q, qd, qdd)
        self._mj.mj_inverse(self.model, self.data)
        return np.array(self.data.qfrc_inverse, dtype=float)

    def mass_matrix(self, q) -> np.ndarray:
        self._set(q, np.zeros(self.dof))
        self._mj.mj_forward(self.model, self.data)
        M = np.zeros((self.dof, self.dof))
        self._mj.mj_fullM(self.model, self.data, M)
        return M

    def gravity(self, q) -> np.ndarray:
        self._set(q, np.zeros(self.dof))
        self._mj.mj_forward(self.model, self.data)
        return np.array(self.data.qfrc_bias, dtype=float)

    def bias(self, q, qd) -> np.ndarray:
        """qfrc_bias = C(q, qd) qd + g(q), MuJoCo's own bias term."""
        self._set(q, qd)
        self._mj.mj_forward(self.model, self.data)
        return np.array(self.data.qfrc_bias, dtype=float)


def _pose(transform) -> tuple[np.ndarray, np.ndarray]:
    import mujoco

    T = np.asarray(transform, dtype=float)
    quat = np.zeros(4)
    mujoco.mju_mat2Quat(quat, T[:3, :3].ravel())
    return T[:3, 3], quat


def _vec(values) -> str:
    return " ".join(f"{float(v):.17g}" for v in np.ravel(values))
