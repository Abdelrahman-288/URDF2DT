"""Vectorized Standard-DH forward kinematics and geometric Jacobian for many joint vectors.

Same equations as ``kinematics.dh_frame_transforms`` and ``jacobian.geometric_jacobian``, but
evaluated for a whole batch of configurations at once with numpy (no Python loop over samples).
Used by inverse kinematics (phase 2) and workspace sampling. ``Q`` has shape (N, dof); the
results have a leading axis of length N. Units: SI, angles in radians.
"""

from __future__ import annotations

import numpy as np

from urdf2dt.dh.types import DHModel, JointType


def _batch(q, dof: int) -> np.ndarray:
    values = np.asarray(q, dtype=float)
    if values.ndim == 1:
        values = values[np.newaxis, :]
    if values.ndim != 2 or values.shape[1] != dof:
        raise ValueError(f"expected q with {dof} columns, got shape {values.shape}")
    if not np.all(np.isfinite(values)):
        raise ValueError("q must be finite")
    return values


def _dh_matrices(a: float, alpha: float, d: np.ndarray, theta: np.ndarray) -> np.ndarray:
    """Standard DH link transforms Rz(theta) Tz(d) Tx(a) Rx(alpha), shape (N, 4, 4)."""
    count = theta.shape[0]
    ct, st = np.cos(theta), np.sin(theta)
    ca, sa = np.cos(alpha), np.sin(alpha)
    matrices = np.zeros((count, 4, 4))
    matrices[:, 0, 0] = ct
    matrices[:, 0, 1] = -st * ca
    matrices[:, 0, 2] = st * sa
    matrices[:, 0, 3] = a * ct
    matrices[:, 1, 0] = st
    matrices[:, 1, 1] = ct * ca
    matrices[:, 1, 2] = -ct * sa
    matrices[:, 1, 3] = a * st
    matrices[:, 2, 1] = sa
    matrices[:, 2, 2] = ca
    matrices[:, 2, 3] = d
    matrices[:, 3, 3] = 1.0
    return matrices


def dh_frames_batch(model: DHModel, q) -> np.ndarray:
    """Base-relative DH frames F0..Fn for each configuration, shape (N, dof + 1, 4, 4).

    The tool transform is not applied here; it is fixed after the last frame.
    """
    values = _batch(q, len(model.rows))
    count = values.shape[0]
    frames = np.empty((count, len(model.rows) + 1, 4, 4))
    current = np.broadcast_to(np.asarray(model.base_transform, dtype=float), (count, 4, 4))
    frames[:, 0] = current
    for index, row in enumerate(model.rows):
        displacement = row.joint_sign * values[:, index]
        if row.joint_type == JointType.PRISMATIC:
            d = row.d + displacement
            theta = np.full(count, row.theta_offset)
        else:
            d = np.full(count, row.d)
            theta = row.theta_offset + displacement
        current = current @ _dh_matrices(row.a, row.alpha, d, theta)
        frames[:, index + 1] = current
    return frames


def dh_fk_batch(model: DHModel, q) -> np.ndarray:
    """Tool pose in the base frame for each configuration, shape (N, 4, 4)."""
    return dh_frames_batch(model, q)[:, -1] @ np.asarray(model.tool_transform, dtype=float)


def dh_pose_and_jacobian_batch(model: DHModel, q) -> tuple[np.ndarray, np.ndarray]:
    """Tool pose (N, 4, 4) and geometric Jacobian (N, 6, dof), linear rows first, base frame."""
    frames = dh_frames_batch(model, q)
    tool = np.asarray(model.tool_transform, dtype=float)
    poses = frames[:, -1] @ tool
    tip = poses[:, :3, 3]
    jacobian = np.zeros((frames.shape[0], 6, len(model.rows)))
    for index, row in enumerate(model.rows):
        origin = frames[:, index, :3, 3]
        axis = row.joint_sign * frames[:, index, :3, 2]
        if row.joint_type == JointType.PRISMATIC:
            jacobian[:, :3, index] = axis
        else:
            jacobian[:, :3, index] = np.cross(axis, tip - origin)
            jacobian[:, 3:, index] = axis
    return poses, jacobian


def dh_jacobian_batch(model: DHModel, q) -> np.ndarray:
    """Geometric Jacobian for each configuration, shape (N, 6, dof)."""
    return dh_pose_and_jacobian_batch(model, q)[1]
