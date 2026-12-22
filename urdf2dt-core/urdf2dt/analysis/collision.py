"""Collision warnings: does the robot touch itself, the floor or an obstacle at a pose?

Each mesh is replaced by a few convex parts that together contain it, or by one convex hull,
which is quicker to build but fills in hollow and L-shaped parts. Either can warn when there is a little
room left, but a clear answer is a clear answer for the shapes in the file. Links that a joint connects, and pairs that already touch at the rest pose, are not compared.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from urdf2dt.model.tree import KinematicTree
from urdf2dt._transforms import rpy_transform
from urdf2dt.shapes import Shape, link_shapes
from urdf2dt.tree_pose import TreePose

TOUCH = 1e-4  # metres: closer than this is a contact
OBSTACLE = "\0"  # starts the name of an obstacle, so it sorts first and is never the name of a link


@dataclass(frozen=True)
class Contact:
    a: str
    b: str  # a link, an obstacle, or "floor"
    distance_m: float  # negative when the shapes overlap


@dataclass(frozen=True)
class Obstacle:
    """Something that stands still near the robot; position and turn (rad) in the base frame, metres."""

    name: str
    kind: str                         # "box" (x, y, z), "cylinder" (radius, height) or "sphere" (radius)
    size: tuple[float, ...]
    xyz: tuple[float, float, float]
    rpy: tuple[float, float, float] = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        count = {"box": 3, "cylinder": 2, "sphere": 1}.get(self.kind)
        if count is None:
            raise ValueError(f"an obstacle is a box, cylinder or sphere, not {self.kind!r}")
        if len(self.size) != count or not all(np.isfinite(v) and v > 0 for v in self.size):
            raise ValueError(f"obstacle '{self.name}' needs {count} size value{'s' if count > 1 else ''} above zero")
        if not np.all(np.isfinite([*self.xyz, *self.rpy])):
            raise ValueError(f"obstacle '{self.name}' has a position that is not a number")


class CollisionChecker:
    """Built once per robot; ``near(q)`` then takes well under a millisecond for most arms."""

    def __init__(self, tree: KinematicTree, pose: TreePose, floor: float | None = None, *,
                 obstacles: Sequence[Obstacle] = (), shapes: dict[str, list[Shape]] | None = None):
        """``shapes``: link_shapes(tree) for a quick, coarser check; the exact parts when left out."""
        import mujoco  # type: ignore[import-untyped]

        self._mj, self.pose, self.floor = mujoco, pose, floor
        self._lock = threading.Lock()  # one set of link poses, used by whoever asks
        spec = mujoco.MjSpec()
        owners: list[str] = []
        self._floor_points: list[tuple[str, np.ndarray, float]] = []
        shapes = link_shapes(tree, exact=True) if shapes is None else shapes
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
        if len({o.name for o in obstacles}) != len(obstacles):
            raise ValueError("two obstacles have the same name")
        for obstacle in obstacles:
            quat = np.zeros(4)
            turn = np.array(rpy_transform(obstacle.xyz, obstacle.rpy), dtype=float)[:3, :3]
            mujoco.mju_mat2Quat(quat, turn.ravel())
            kind = {"box": mujoco.mjtGeom.mjGEOM_BOX, "cylinder": mujoco.mjtGeom.mjGEOM_CYLINDER,
                    "sphere": mujoco.mjtGeom.mjGEOM_SPHERE}[obstacle.kind]
            size = {"box": [v / 2 for v in obstacle.size], "cylinder": [obstacle.size[0], obstacle.size[-1] / 2, 0],
                    "sphere": [obstacle.size[0], 0, 0]}[obstacle.kind]
            spec.worldbody.add_geom(type=kind, size=size, pos=obstacle.xyz, quat=quat)
        placed = [OBSTACLE + o.name for o in obstacles]
        self._pairs: np.ndarray = np.empty((0, 2), dtype=int)
        self.ignored: tuple[tuple[str, str], ...] = ()
        if not owners:
            return
        self.model = spec.compile()
        self.data = mujoco.MjData(self.model)
        # MuJoCo numbers the geoms of the world body first, so the obstacles come before the links.
        self._geoms = owners = placed + owners
        self._pairs = _candidate_pairs(pose, owners)
        resting = {(c.a, c.b) for c in self.near([_rest(tree, n) for n in pose.names], 0.0) if c.b in shapes}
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
        contacts = [Contact(b, a.removeprefix(OBSTACLE), float(d)) if a.startswith(OBSTACLE) else Contact(a, b, float(d))
                    for (a, b), d in closest.items()]
        return sorted(contacts, key=lambda c: c.distance_m)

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
    base = _rigid_group(pose, pose.root)
    # The base stands where it stands: only what moves can hit an obstacle.
    beside = [(i, k) for i in range(len(owners)) for k in range(i + 1, len(owners))
              if owners[i].startswith(OBSTACLE) and not owners[k].startswith(OBSTACLE) and owners[k] not in base]
    links = [i for i, name in enumerate(owners) if not name.startswith(OBSTACLE)]
    touching = {frozenset((group[j.parent], group[j.child])) for j in pose.joints if j.movable}
    pairs = [(i, k) for at, i in enumerate(links) for k in links[at + 1:]
             if group[owners[i]] != group[owners[k]]
             and frozenset((group[owners[i]], group[owners[k]])) not in touching]
    return np.array(beside + pairs, dtype=int).reshape(-1, 2)
