"""Would a standing robot tip over? Whole-robot centre of mass against the area its lowest parts cover."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

from urdf2dt.dynamics.inertia import usable
from urdf2dt.shapes import link_shapes


@dataclass(frozen=True)
class Balance:
    mass_kg: float
    centre_m: tuple[float, float, float]
    support_links: tuple[str, ...]
    support_m: tuple[tuple[float, float], ...]  # corners, base-frame x-y
    margin_m: float  # inside the support area when positive


def balance(robot: Any, q: Sequence[float], height: float = 0.01) -> Balance:
    """Static check on level ground (z of the base frame up). Parts within ``height`` m of the lowest point carry the robot."""
    from scipy.spatial import ConvexHull, QhullError

    links = robot.tree_pose().links(q)
    masses = [(usable(inertia), links[name]) for name, inertia in robot.tree.inertials if name in links]
    total = sum(m.mass for m, _ in masses)
    if total <= 0:
        raise ValueError("the file gives no mass for any link; open it with estimated masses to check balance")
    centre = np.sum([m.mass * (T[:3, :3] @ m.com_vector() + T[:3, 3]) for m, T in masses], axis=0) / total
    points, owner = [], []
    for name, shapes in link_shapes(robot.tree).items():
        for shape in shapes:
            world = shape.points @ links[name][:3, :3].T + links[name][:3, 3] - [0, 0, shape.radius]
            points.append(world)
            owner += [name] * len(world)
    if not points:
        raise ValueError("the file has no shapes that could stand on the ground")
    cloud = np.vstack(points)
    low = cloud[:, 2] <= cloud[:, 2].min() + height
    ground = cloud[low, :2]
    carrying = tuple(dict.fromkeys(name for name, on in zip(owner, low) if on))
    try:
        hull = ConvexHull(ground)
        margin = float(-(hull.equations[:, :2] @ centre[:2] + hull.equations[:, 2]).max())
        corners = ground[hull.vertices]
    except (QhullError, ValueError):  # a point or a line carries it: no area to stand on
        margin = -float(np.linalg.norm(ground - centre[:2], axis=1).min())
        corners = ground[:1]
    x, y, z = (float(v) for v in centre)
    return Balance(float(total), (x, y, z), carrying, tuple((float(a), float(b)) for a, b in corners), margin)
