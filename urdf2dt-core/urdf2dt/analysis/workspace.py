"""Workspace sampling: random joint vectors within the limits, with tool position and manipulability.

Joints are drawn uniformly inside their limits (continuous joints: [-pi, pi]). Each batch of
configurations is evaluated with the vectorized DH kernel, so 100,000 samples take seconds.
Results are stored as one compressed ``.npz`` file, which the storage layer keeps as a report
of a model version (``format = "workspace-npz"``).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from math import pi

import numpy as np

from urdf2dt.analysis.manipulability import SINGULAR_THRESHOLD, manipulability_batch
from urdf2dt.batch_kinematics import dh_pose_and_jacobian_batch
from urdf2dt.coupling import Coupling
from urdf2dt.dh.types import DHModel

WORKSPACE_FORMAT = "workspace-npz"
UNLIMITED_RANGE = (-pi, pi)


@dataclass(frozen=True)
class WorkspaceSample:
    """Joint samples with the tool position (base frame, metres) and manipulability of each."""

    joints: np.ndarray  # (N, dof), radians or metres
    points: np.ndarray  # (N, 3)
    manipulability: np.ndarray  # (N,), Yoshikawa measure
    smallest_singular_value: np.ndarray  # (N,)
    singular: np.ndarray  # (N,) bool, smallest singular value below SINGULAR_THRESHOLD
    seed: int

    def __len__(self) -> int:
        return int(self.joints.shape[0])

    def to_npz_bytes(self) -> bytes:
        buffer = io.BytesIO()
        np.savez_compressed(
            buffer, joints=self.joints, points=self.points, manipulability=self.manipulability,
            smallest_singular_value=self.smallest_singular_value, singular=self.singular,
            seed=np.array(self.seed, dtype=np.int64), threshold=np.array(SINGULAR_THRESHOLD),
        )
        return buffer.getvalue()

    @classmethod
    def from_npz_bytes(cls, content: bytes) -> "WorkspaceSample":
        with np.load(io.BytesIO(content), allow_pickle=False) as data:
            return cls(
                joints=data["joints"], points=data["points"], manipulability=data["manipulability"],
                smallest_singular_value=data["smallest_singular_value"], singular=data["singular"],
                seed=int(data["seed"]),
            )


def sample_workspace(model: DHModel, lower, upper, count: int, *, seed: int = 0,
                     batch_size: int = 20_000, coupling: Coupling | None = None) -> WorkspaceSample:
    """Evaluate ``count`` uniform random configurations within ``lower``..``upper``.

    The same ``seed`` always gives the same samples. ``batch_size`` bounds the working memory.
    """
    if type(count) is not int or count < 1:
        raise ValueError("count must be a positive integer")
    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("batch_size must be a positive integer")
    dof = len(model.rows) if coupling is None else len(coupling.names)
    low = np.asarray(lower, dtype=float)
    high = np.asarray(upper, dtype=float)
    if low.shape != (dof,) or high.shape != (dof,) or np.any(low > high):
        raise ValueError(f"limits must hold {dof} ordered (lower, upper) pairs")
    low = np.where(np.isfinite(low), low, UNLIMITED_RANGE[0])
    high = np.where(np.isfinite(high), high, UNLIMITED_RANGE[1])
    joints = np.random.default_rng(seed).uniform(low, high, size=(count, dof))
    points = np.empty((count, 3))
    measure = np.empty(count)
    smallest = np.empty(count)
    singular = np.empty(count, dtype=bool)
    for start in range(0, count, batch_size):
        stop = min(start + batch_size, count)
        chunk = joints[start:stop]
        poses, jacobians = dh_pose_and_jacobian_batch(model, chunk if coupling is None else coupling.expand(chunk))
        if coupling is not None:
            jacobians = jacobians @ coupling.matrix
        points[start:stop] = poses[:, :3, 3]
        measure[start:stop], _, smallest[start:stop], singular[start:stop] = manipulability_batch(jacobians)
    return WorkspaceSample(joints=joints, points=points, manipulability=measure,
                           smallest_singular_value=smallest, singular=singular, seed=seed)
