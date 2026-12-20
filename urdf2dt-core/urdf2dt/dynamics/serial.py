"""Our own reference dynamics for a serial chain: recursive Newton-Euler (phase 3, step 2).

Pinocchio has no Windows wheel, so this numpy code is the independent reference used by the
tests (see docs/PROGRESS.md). Quantities are SI, in the chain's base frame:
q in rad or m, tau in N m or N, M in kg m^2 (or kg m^2/rad^2 mix for prismatic), and gravity
acts along -z of the base frame (the base link's own z axis, as the URDF gives it).

Fixed joints are zero-DOF links: their inertia is kept, and no torque is read from them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from urdf2dt.dh.types import JointType, KinematicChain
from urdf2dt.dynamics.inertia import LinkInertia, usable
from urdf2dt.kinematics import urdf_link_transforms

GRAVITY_BASE = np.array([0.0, 0.0, -9.81])
Vec = Sequence[float] | np.ndarray


@dataclass(frozen=True)
class SerialDynamics:
    """Per-link data of a serial chain in the form the recursion needs."""

    chain: KinematicChain
    masses: np.ndarray         # (n,)
    coms: np.ndarray           # (n, 3) centre of mass in each link frame
    inertias: np.ndarray       # (n, 3, 3) about the centre of mass, link frame
    axes: np.ndarray           # (n, 3) joint axis in the joint frame
    movable: tuple[bool, ...]
    prismatic: tuple[bool, ...]
    gravity: np.ndarray = field(default_factory=lambda: GRAVITY_BASE.copy())

    @property
    def dof(self) -> int:
        return sum(self.movable)

    @classmethod
    def from_inertias(cls, chain: KinematicChain, inertias: Sequence[LinkInertia | None]) -> "SerialDynamics":
        """Build from one inertial per chain joint (its child link), None for absent data."""
        if len(inertias) != len(chain.joints):
            raise ValueError("one inertia per chain joint is required")
        values = [usable(v) for v in inertias]
        return cls(
            chain=chain,
            masses=np.array([v.mass for v in values], dtype=float),
            coms=np.array([v.com for v in values], dtype=float).reshape(-1, 3),
            inertias=np.array([v.inertia_matrix() for v in values], dtype=float).reshape(-1, 3, 3),
            axes=np.array([joint.axis for joint in chain.joints], dtype=float).reshape(-1, 3),
            movable=tuple(joint.joint_type != JointType.FIXED for joint in chain.joints),
            prismatic=tuple(joint.joint_type == JointType.PRISMATIC for joint in chain.joints),
        )


def rnea(dyn: SerialDynamics, q: Vec, qd: Vec, qdd: Vec,
         *, gravity: bool = True) -> np.ndarray:
    """Joint torques (or forces) for accelerations ``qdd``: tau = M qdd + C qd + g.

    With ``gravity=False`` the gravity term is dropped; with ``qd=0, qdd=0`` the result is g(q).
    """
    q, qd, qdd = _vector(q, dyn.dof, "q"), _vector(qd, dyn.dof, "qd"), _vector(qdd, dyn.dof, "qdd")
    return _rnea(dyn, _frames(dyn, q), qd, qdd, gravity=gravity)


def _rnea(dyn: SerialDynamics, frames: tuple[np.ndarray, np.ndarray], qd: np.ndarray, qdd: np.ndarray,
          *, gravity: bool) -> np.ndarray:
    origins, rotations = frames
    n = len(dyn.chain.joints)

    # Forward pass: angular velocity and acceleration, origin acceleration, COM accelerations.
    w = [np.zeros(3)]
    wd = [np.zeros(3)]
    ao = [-dyn.gravity if gravity else np.zeros(3)]
    force = [np.zeros(3)] * (n + 1)
    moment = [np.zeros(3)] * (n + 1)
    s_vec = [np.zeros(3)] * (n + 1)
    axis_world = [np.zeros(3)] * (n + 1)
    motion = 0
    for k in range(1, n + 1):
        i = k - 1
        r = origins[k] - origins[k - 1]
        z = rotations[k] @ dyn.axes[i]
        axis_world[k] = z
        w_prev, wd_prev = w[-1], wd[-1]
        if dyn.movable[i]:
            rate = qd[motion]
            accel = qdd[motion]
            motion += 1
        else:
            rate = accel = 0.0
        if dyn.prismatic[i]:
            w_k, wd_k = w_prev, wd_prev
            rel = z * rate
            a_k = (ao[-1] + _cross(wd_prev, r) + _cross(w_prev, _cross(w_prev, r))
                   + z * accel + 2.0 * _cross(w_k, rel))
        else:
            w_k = w_prev + z * rate
            wd_k = wd_prev + z * accel + _cross(w_prev, z * rate)
            a_k = ao[-1] + _cross(wd_prev, r) + _cross(w_prev, _cross(w_prev, r))
        w.append(w_k)
        wd.append(wd_k)
        ao.append(a_k)
        s = rotations[k] @ dyn.coms[i]
        s_vec[k] = s
        ac = a_k + _cross(wd_k, s) + _cross(w_k, _cross(w_k, s))
        mass = dyn.masses[i]
        inertia_world = rotations[k] @ dyn.inertias[i] @ rotations[k].T
        force[k] = mass * ac
        moment[k] = inertia_world @ wd_k + _cross(w_k, inertia_world @ w_k)

    # Backward pass: forces and couples transmitted to each link from its parent.
    tau = np.zeros(dyn.dof)
    f_next: np.ndarray = np.zeros(3)
    n_next: np.ndarray = np.zeros(3)
    motion = dyn.dof
    for k in range(n, 0, -1):
        i = k - 1
        f_k = force[k] + f_next
        n_k = moment[k] + n_next + _cross(s_vec[k], force[k])
        if k < n:
            n_k = n_k + _cross(origins[k + 1] - origins[k], f_next)
        if dyn.movable[i]:
            motion -= 1
            z = axis_world[k]
            tau[motion] = z @ f_k if dyn.prismatic[i] else z @ n_k
        f_next, n_next = f_k, n_k
    return tau


def mass_matrix(dyn: SerialDynamics, q: Vec) -> np.ndarray:
    """M(q) = sum_k m_k Jv_k' Jv_k + Jw_k' I_k Jw_k, from one set of link Jacobians.

    Same matrix as RNEA column by column (checked in tests), computed in a few numpy calls.
    Link k is moved by every movable joint i <= k; fixed joints contribute no column.
    """
    origins, rotations = _frames(dyn, _vector(q, dyn.dof, "q"))
    return _mass_from_frames(dyn, origins, rotations)


def _mass_from_frames(dyn: SerialDynamics, origins: np.ndarray, rotations: np.ndarray) -> np.ndarray:
    n = len(dyn.chain.joints)
    R = rotations[1:]                                   # link k (child of joint k), world frame
    axis = np.einsum("kab,kb->ka", R, dyn.axes)         # joint axis, world, per joint i
    joint_point = origins[1:]                           # a point on each joint's axis
    com = origins[1:] + np.einsum("kab,kb->ka", R, dyn.coms)
    movable = np.array(dyn.movable, dtype=bool)
    prismatic = np.array(dyn.prismatic, dtype=bool)
    moves = np.tril(np.ones((n, n), dtype=bool)) & movable[None, :]   # [k, i]: joint i moves link k
    revolute = moves & ~prismatic[None, :]
    linear = np.where(prismatic[None, :, None], axis[None], np.cross(axis[None], com[:, None] - joint_point[None]))
    Jv = linear * moves[..., None]
    Jw = axis[None] * revolute[..., None]
    inertia = np.einsum("kab,kbc,kdc->kad", R, dyn.inertias, R)
    M = np.einsum("k,kia,kja->ij", dyn.masses, Jv, Jv) + np.einsum("kia,kab,kjb->ij", Jw, inertia, Jw)
    idx = np.flatnonzero(movable)
    return M[np.ix_(idx, idx)]


def _frames(dyn: SerialDynamics, q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    frames = np.asarray(urdf_link_transforms(dyn.chain, q.tolist()), dtype=float)
    return frames[:, :3, 3], frames[:, :3, :3]


def _cross(a, b):
    """Cross product for 3-vectors; np.cross costs about 10 times more per call."""
    return np.array((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))


def gravity_torque(dyn: SerialDynamics, q: Vec) -> np.ndarray:
    """g(q): torques that hold the chain at rest against gravity."""
    zero = np.zeros(dyn.dof)
    return rnea(dyn, q, zero, zero, gravity=True)


def coriolis_torque(dyn: SerialDynamics, q: Vec, qd: Vec) -> np.ndarray:
    """C(q, qd) qd: Coriolis and centrifugal torques (no gravity)."""
    zero = np.zeros(dyn.dof)
    return rnea(dyn, q, qd, zero, gravity=False)


def inverse_dynamics(dyn: SerialDynamics, q: Vec, qd: Vec, qdd: Vec) -> np.ndarray:
    return rnea(dyn, q, qd, qdd, gravity=True)


def forward_dynamics(dyn: SerialDynamics, q: Vec, qd: Vec, tau: Vec) -> np.ndarray:
    """qdd = M^-1 (tau - C qd - g). Raises numpy.linalg.LinAlgError when M is singular.

    One RNEA call gives C qd + g together (its acceleration term is zero).
    """
    tau = _vector(tau, dyn.dof, "tau")
    q, qd = _vector(q, dyn.dof, "q"), _vector(qd, dyn.dof, "qd")
    frames = _frames(dyn, q)                      # shared by the mass matrix and the bias term
    bias = _rnea(dyn, frames, qd, np.zeros(dyn.dof), gravity=True)
    return np.linalg.solve(_mass_from_frames(dyn, *frames), tau - bias)


def potential_energy(dyn: SerialDynamics, q: Vec) -> float:
    """V(q) = -sum m_k g . c_k, with c_k the COM in the base frame."""
    frames = [np.asarray(T, dtype=float) for T in urdf_link_transforms(dyn.chain, _vector(q, dyn.dof, "q").tolist())]
    energy = 0.0
    for k in range(1, len(frames)):
        com = frames[k][:3, 3] + frames[k][:3, :3] @ dyn.coms[k - 1]
        energy -= dyn.masses[k - 1] * (dyn.gravity @ com)
    return float(energy)


def _vector(values: Vec, size: int, name: str) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    if array.shape != (size,):
        raise ValueError(f"{name} must have {size} values, got shape {array.shape}")
    return array
