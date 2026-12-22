"""Linked (mimic) joints: the few values a person sets, and the joint values they give.

A DH table has one row per joint. When joints are linked (a gripper's fingers), the robot's ``q``
holds only the independent ones, and ``full = matrix @ q + offset`` gives every row its value. The
same matrix carries velocities, and its transpose carries torques back to the driving joints.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import inf

import numpy as np

from urdf2dt.dh.types import JointType
from urdf2dt.model.tree import KinematicTree, TreeJoint


@dataclass(frozen=True)
class Coupling:
    names: tuple[str, ...]           # independent joints, in the order of q
    types: tuple[JointType, ...]
    lower: np.ndarray
    upper: np.ndarray
    matrix: np.ndarray               # (rows, independent)
    offset: np.ndarray               # (rows,)

    def expand(self, q) -> np.ndarray:
        """Value of every DH row; works on one vector or on a batch (N, independent)."""
        values = np.asarray(q, dtype=float)
        if values.shape[-1:] != (len(self.names),):
            raise ValueError(f"expected {len(self.names)} joint coordinates, got shape {values.shape}")
        return values @ self.matrix.T + self.offset


def coupling_of(tree: KinematicTree, path: tuple[TreeJoint, ...]) -> Coupling | None:
    """The coupling of the joints on ``path``; None when none of them is linked."""
    rows = [j for j in path if j.movable]
    if all(j.mimic is None for j in rows):
        return None
    by_name = {j.name: j for j in tree.joints}
    drivers: list[TreeJoint] = []
    for joint in rows:  # a driver may sit on another branch: it is still the value to set
        driver = joint if joint.mimic is None else by_name[joint.mimic.joint]
        if driver not in drivers:
            drivers.append(driver)
    matrix = np.zeros((len(rows), len(drivers)))
    offset = np.zeros(len(rows))
    for i, joint in enumerate(rows):
        if joint.mimic is None:
            matrix[i, drivers.index(joint)] = 1.0
        else:
            matrix[i, drivers.index(by_name[joint.mimic.joint])] = joint.mimic.multiplier
            offset[i] = joint.mimic.offset
    limits = [d.joint.limit for d in drivers]
    return Coupling(
        names=tuple(d.name for d in drivers), types=tuple(d.joint_type for d in drivers),
        lower=np.array([-inf if v is None else v.lower for v in limits]),
        upper=np.array([inf if v is None else v.upper for v in limits]), matrix=matrix, offset=offset)
