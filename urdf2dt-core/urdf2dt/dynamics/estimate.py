"""Mass and inertia guessed from the shapes of links whose URDF gives none. An estimate, never data.

Each shape is taken as a solid convex body of one density. The real part is hollow and made of several
materials, so a single link can easily be wrong by a factor of two or more; see DENSITY.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from urdf2dt.dynamics.inertia import LinkInertia, usable
from urdf2dt.model.tree import KinematicTree
from urdf2dt.parser.urdf_input import URDFIssue
from urdf2dt.shapes import Shape, link_shapes

DENSITY = 900.0  # kg/m^3 of hull volume: the middle value of the robots here; half of them lie between 550 and 1230 (scripts/calibrate_density.py)


def solid(shape: Shape) -> tuple[float, np.ndarray, np.ndarray]:
    """(volume, centre, second moment of volume about the centre) of a convex shape."""
    if shape.radius > 0:
        volume = 4 / 3 * np.pi * shape.radius**3
        return volume, shape.points[0], np.eye(3) * volume * shape.radius**2 / 5
    from scipy.spatial import ConvexHull, QhullError

    try:
        hull = ConvexHull(shape.points)
    except QhullError:
        return 0.0, shape.points.mean(axis=0), np.zeros((3, 3))
    inside = shape.points.mean(axis=0)
    corners = shape.points[hull.simplices] - inside  # tetrahedra from an inside point
    volumes = np.abs(np.linalg.det(corners)) / 6
    total = volumes.sum()
    centre = (volumes[:, None] * corners.sum(axis=1) / 4).sum(axis=0) / total
    sums = corners.sum(axis=1)
    second = (np.einsum("n,nki,nkj->ij", volumes, corners, corners) + np.einsum("n,ni,nj->ij", volumes, sums, sums)) / 20
    return float(total), inside + centre, second - total * np.outer(centre, centre)


def estimate(shapes: list[Shape], density: float = DENSITY) -> LinkInertia | None:
    """Mass, centre of mass and inertia of a link made of ``shapes``; None when they have no volume."""
    parts = [solid(s) for s in shapes]
    volume = sum(p[0] for p in parts)
    if volume <= 0:
        return None
    centre = np.sum([p[0] * p[1] for p in parts], axis=0) / volume
    second = np.sum([p[2] + p[0] * np.outer(p[1] - centre, p[1] - centre) for p in parts], axis=0)
    inertia = density * (np.trace(second) * np.eye(3) - second)
    return LinkInertia(density * volume, tuple(float(v) for v in centre),
                       tuple(tuple(float(v) for v in row) for row in inertia))


def with_estimated_masses(tree: KinematicTree) -> tuple[KinematicTree, tuple[URDFIssue, ...]]:
    """The tree with an estimate for each link that has a shape but no usable mass; one note per link."""
    lacking = {name for name, inertia in tree.inertials if usable(inertia).mass <= 0}
    shapes = link_shapes(tree) if lacking else {}
    found = {name: value for name in lacking if name in shapes and (value := estimate(shapes[name])) is not None}
    notes = tuple(URDFIssue("inertia_estimated", f"Link '{name}': the file gives no mass; {found[name].mass:.3g} kg was "
                            f"estimated from its shape at {DENSITY:.0f} kg/m^3.", name)
                  for name, _ in tree.inertials if name in found)
    return replace(tree, inertials=tuple((n, found.get(n, i)) for n, i in tree.inertials)), notes
