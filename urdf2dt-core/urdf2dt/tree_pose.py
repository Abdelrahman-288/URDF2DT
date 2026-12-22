"""Poses of every link of a robot, for showing and checking the parts that are not on the chosen chain."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np

from urdf2dt._transforms import axis_motion, rpy_transform
from urdf2dt.dh.types import JointType
from urdf2dt.model.tree import KinematicTree, TreeJoint


@dataclass(frozen=True)
class TreePose:
    """``joints`` run from the root outwards; joints outside ``names`` stay at rest (zero, or the nearest limit)."""

    root: str
    base: str
    names: tuple[str, ...]
    joints: tuple[TreeJoint, ...]
    origins: tuple[np.ndarray, ...]

    @classmethod
    def of(cls, tree: KinematicTree, base: str, names: Sequence[str]) -> "TreePose":
        root = base
        while (parent := tree.parent_joint(root)) is not None:
            root = parent.parent
        children: dict[str, list[TreeJoint]] = {}
        for joint in tree.joints:
            children.setdefault(joint.parent, []).append(joint)
        ordered, pending = [], [root]
        while pending:
            below = children.get(pending.pop(0), [])
            ordered.extend(below)
            pending.extend(j.child for j in below)
        return cls(root, base, tuple(names), tuple(ordered),
                   tuple(np.array(rpy_transform(j.joint.xyz, j.joint.rpy), dtype=float) for j in ordered))

    def joint_values(self, q: Sequence[float]) -> dict[str, float]:
        """Value of every movable joint: ``q``, joints linked to it, and the rest at rest."""
        given = dict(zip(self.names, (float(v) for v in q)))
        values: dict[str, float] = {}
        for joint in self.joints:
            if joint.actuated:
                limit = joint.joint.limit
                rest = 0.0 if limit is None else min(max(0.0, limit.lower), limit.upper)
                values[joint.name] = given.get(joint.name, rest)
        for joint in self.joints:
            if joint.movable and joint.mimic is not None:
                values[joint.name] = joint.mimic.multiplier * values.get(joint.mimic.joint, 0.0) + joint.mimic.offset
        return values

    def links(self, q: Sequence[float]) -> dict[str, np.ndarray]:
        """4x4 pose of each link in the base frame."""
        values = self.joint_values(q)
        poses = {self.root: np.eye(4)}
        for joint, origin in zip(self.joints, self.origins):
            pose = poses[joint.parent] @ origin
            if joint.movable:
                pose = pose @ np.array(axis_motion(joint.joint.axis, values[joint.name],
                                                   joint.joint_type == JointType.PRISMATIC))
            poses[joint.child] = pose
        if self.base != self.root:
            to_base = np.linalg.inv(poses[self.base])
            poses = {name: to_base @ pose for name, pose in poses.items()}
        return poses
