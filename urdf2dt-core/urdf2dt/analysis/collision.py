"""Collision warnings: does the robot touch itself or the floor at a pose?

Each link shape is replaced by its convex hull, so a hollow or L-shaped part counts as filled in: the
check can warn when there is a little room left, but a clear answer is a clear answer for the shapes in
the file. Links that a joint connects, and pairs that already touch at the rest pose, are not compared.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from urdf2dt.model.tree import KinematicTree
from urdf2dt.shapes import link_shapes
from urdf2dt.tree_pose import TreePose

TOUCH = 1e-4  # metres: closer than this is a contact


@dataclass(frozen=True)
class Contact:
    a: str
    b: str  # a link, or "floor"
    distance_m: float  # negative when the shapes overlap


class CollisionChecker:
    """Built once per robot; ``near(q)`` then takes well under a millisecond for most arms."""

    def __init__(self, tree: KinematicTree, pose: TreePose, floor: float | None = None):
        import mujoco  # type: ignore[import-untyped]

        self._mj, self.pose, self.floor = mujoco, pose, floor
        self._lock = threading.Lock()  # one set of link poses, used by whoever asks
        spec = mujoco.MjSpec()
        owners: list[str] = []
        self._floor_points: list[tuple[str, np.ndarray, float]] = []
        shapes = link_shapes(tree)
        self.unchecked = tuple(name for name in tree.links if name not in shapes)  # nothing to compare
        for link, items in shapes.items():
            body = spec.worldbody.add_body(name=link, mocap=True)
            for item in items:
                if item.radius > 0:
                    body.add_geom(type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[item.radius, 0, 0], pos=item.points[0])
                else:
                    mesh = spec.add_mesh(name=f"m{len(owners)}", uservert=_thick(item.points).ravel())
                    mesh.inertia = mujoco.mjtMeshInertia.mjMESH_INERTIA_CONVEX
                    body.add_geom(type=mujoco.mjtGeom.mjGEOM_MESH, meshname=mesh.name)
                owners.append(link)
                self._floor_points.append((link, item.points, item.radius))
        self.links = tuple(shapes)
        self._pairs: np.ndarray = np.empty((0, 2), dtype=int)
        self.ignored: tuple[tuple[str, str], ...] = ()
        if not owners:
            return
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)
        self._geoms = owners
        self._pairs = _candidate_pairs(pose, owners)
        resting = {(c.a, c.b) for c in self.near([_rest(tree, n) for n in pose.names], 0.0) if c.b != "floor"}
        self.ignored = tuple(sorted(resting))
        self._pairs = self._pairs[[_names(owners, p) not in resting for p in self._pairs]]

    def near(self, q: Sequence[float], margin: float = 0.0) -> list[Contact]:
        """Link pairs closer than ``margin`` metres (0: only those that touch), nearest first."""
        with self._lock:
            return self._near(q, margin)

    def _near(self, q: Sequence[float], margin: float) -> list[Contact]:
        links = self.pose.links(q)
        closest: dict[tuple[str, str], float] = {}
        limit = max(margin, TOUCH)
        if len(self._pairs):
            for i, name in enumerate(self.links):
                self.data.mocap_pos[i] = links[name][:3, 3]
                self._mj.mju_mat2Quat(self.data.mocap_quat[i], links[name][:3, :3].ravel())
            self._mj.mj_kinematics(self.model, self.data)
            centres, reach = self.data.geom_xpos, self.model.geom_rbound
            a, b = self._pairs.T
            may_touch = np.linalg.norm(centres[a] - centres[b], axis=1) <= reach[a] + reach[b] + limit
            for first, second in self._pairs[may_touch]:
                distance = self._mj.mj_geomDistance(self.model, self.data, first, second, limit, None)
                if distance < limit:
                    key = _names(self._geoms, (first, second))
                    closest[key] = min(distance, closest.get(key, np.inf))
        if self.floor is not None:
            fixed = _rigid_group(self.pose, self.pose.root)  # what stands on the floor
            for link, points, radius in self._floor_points:
                if link not in fixed:
                    pose = links[link]
                    distance = float((points @ pose[2, :3]).min() + pose[2, 3] - radius - self.floor)
                    if distance < limit:
                        closest[link, "floor"] = min(distance, closest.get((link, "floor"), np.inf))
        return sorted((Contact(a, b, float(d)) for (a, b), d in closest.items()), key=lambda c: c.distance_m)

    def free(self, q: Sequence[float]) -> bool:
        return not self.near(q)


def _names(owners: list[str], pair: Any) -> tuple[str, str]:
    a, b = sorted((owners[pair[0]], owners[pair[1]]))
    return a, b


def _rest(tree: KinematicTree, name: str) -> float:
    limit = next(j.joint.limit for j in tree.joints if j.name == name)
    return 0.0 if limit is None else min(max(0.0, limit.lower), limit.upper)


def _thick(points: np.ndarray) -> np.ndarray:
    """MuJoCo needs a solid: a flat plate gets 0.1 mm of thickness."""
    if np.linalg.matrix_rank(points - points.mean(axis=0), tol=1e-6) >= 3:
        return points
    return np.vstack([points + [dx, dy, dz] for dx in (-5e-5, 5e-5) for dy in (-5e-5, 5e-5) for dz in (-5e-5, 5e-5)])


def _groups(pose: TreePose) -> dict[str, str]:
    """Each link's rigid group (links joined by fixed joints), named after its first link."""
    group = {pose.root: pose.root}
    for joint in pose.joints:
        group[joint.child] = joint.child if joint.movable else group[joint.parent]
    return group


def _rigid_group(pose: TreePose, link: str) -> set[str]:
    group = _groups(pose)
    return {name for name, first in group.items() if first == group[link]}


def _candidate_pairs(pose: TreePose, owners: list[str]) -> np.ndarray:
    group = _groups(pose)
    touching = {frozenset((group[j.parent], group[j.child])) for j in pose.joints if j.movable}
    pairs = [(i, k) for i in range(len(owners)) for k in range(i + 1, len(owners))
             if group[owners[i]] != group[owners[k]]
             and frozenset((group[owners[i]], group[owners[k]])) not in touching]
    return np.array(pairs, dtype=int).reshape(-1, 2)
