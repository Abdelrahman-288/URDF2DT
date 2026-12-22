"""Link shapes as convex point sets, for collision checks and mass estimates (never for drawing)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from urdf2dt._transforms import rpy_transform
from urdf2dt.convex_parts import convex_parts
from urdf2dt.geometry_read import Visual, read_visuals
from urdf2dt.model.tree import KinematicTree


@dataclass(frozen=True)
class Shape:
    """One convex solid in its link's frame: the points, pushed out by ``radius`` (spheres are one point)."""

    link: str
    points: np.ndarray  # (N, 3)
    radius: float = 0.0


def link_shapes(tree: KinematicTree, exact: bool = False) -> dict[str, list[Shape]]:
    """Shapes of every link: its <collision> elements, or its <visual> ones when it has none.

    ``exact`` gives a mesh as several convex parts (convex_parts.py) instead of one hull around all of it.
    """
    source = tree.source.source_path
    path = None if source is None else Path(source)
    found: dict[str, list[Shape]] = {}
    for tag in ("collision", "visual"):
        links = tuple(name for name in tree.links if name not in found)
        for item in read_visuals(tree.source.content, path, links, tag):
            shapes = _shapes(item, exact)
            if shapes:
                found.setdefault(item.link, []).extend(shapes)
    return found


def _shapes(item: Visual, exact: bool) -> list[Shape]:
    radius = 0.0
    if item.kind == "box":
        parts = [box_corners(item.size)]
    elif item.kind == "cylinder":
        r, length = item.size
        turn = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        ring = np.stack([r * np.cos(turn), r * np.sin(turn)], axis=1)
        parts = [np.vstack([np.c_[ring, np.full(24, z)] for z in (-length / 2, length / 2)])]
    elif item.kind == "sphere":
        parts, radius = [np.zeros((1, 3))], item.size[0]
    elif item.kind == "mesh" and item.mesh_path is not None:
        try:
            parts = [p * item.scale for p in _mesh_parts(str(item.mesh_path), item.mesh_path.stat().st_mtime_ns, exact)]
        except Exception:  # noqa: BLE001  (an unreadable mesh is left out, as the 3D view does)
            return []
    else:
        return []
    origin = np.array(rpy_transform(item.origin_xyz, item.origin_rpy), dtype=float)
    return [Shape(item.link, points @ origin[:3, :3].T + origin[:3, 3], radius) for points in parts
            if len(points) and np.all(np.isfinite(points)) and (radius > 0 or np.ptp(points, axis=0).max() > 0)]


def box_corners(size: Sequence[float]) -> np.ndarray:
    corners: np.ndarray = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * size
    return corners


@lru_cache(maxsize=1024)
def _mesh_parts(path: str, _modified: int, exact: bool) -> list[np.ndarray]:
    """Corner points of the convex hull of a mesh file, or of its convex parts, before its URDF scale."""
    from scipy.spatial import ConvexHull, QhullError

    if path.lower().endswith(".stl"):
        from urdf2dt.meshes import read_stl

        points: np.ndarray = np.asarray(read_stl(Path(path).read_bytes()), dtype=float).reshape(-1, 3)
    else:
        import trimesh

        whole: Any = trimesh.load_scene(path).to_geometry()
        points = np.asarray(whole.triangles, dtype=float).reshape(-1, 3)  # node transforms applied
    if exact:
        return convex_parts(points.reshape(-1, 3, 3))
    points = np.unique(points, axis=0)
    try:
        return [points[ConvexHull(points).vertices]]
    except QhullError:  # flat: a plate with no thickness
        low, high = points.min(axis=0), points.max(axis=0)
        return [np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])]
