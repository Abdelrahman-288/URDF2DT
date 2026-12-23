"""A mesh as a few convex parts, so hollow and L-shaped links are not treated as filled in.

The surface is cut by planes along the axes, always where the convex hulls lose the most empty space.
Every part is the hull of everything on its side of the cuts, inside of the solid included, so together
the parts always contain the whole shape: a check with them can warn slightly early, never too late.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from urdf2dt.meshes import simplify

MAX_PARTS = 24
SMALL_GAIN = 0.01  # stop when the best cut removes less than this share of the whole hull
CUTS = (0.25, 0.5, 0.75)
COARSE = 1500      # triangles of the copy used to choose the cuts
SAMPLE = 300       # of those, the ones used to compare the possible next cuts


@dataclass(frozen=True)
class _Part:
    surface: np.ndarray           # (T, 3, 3)
    low: tuple[float, ...]        # the cuts around it, -inf or inf where there is none
    high: tuple[float, ...]
    corners: np.ndarray           # hull corner points
    volume: float


def convex_parts(triangles: np.ndarray, max_parts: int = MAX_PARTS) -> list[np.ndarray]:
    """Hull corner points of each part of a (T, 3, 3) triangle surface.

    The cuts are chosen on a coarse copy, which is quick; the parts are then made from every triangle.
    """
    coarse = simplify(triangles, COARSE, cells=48)
    parts = _split(coarse, max_parts) if len(coarse) else []
    if len(parts) < 2:
        return [_hull(triangles.reshape(-1, 3))[0]]
    whole = []
    for part in parts:
        surface = triangles
        for axis in range(3):
            if np.isfinite(part.low[axis]):
                surface = cut(surface, axis, part.low[axis])[1]
            if np.isfinite(part.high[axis]):
                surface = cut(surface, axis, part.high[axis])[0]
        if len(surface):
            whole.append(_part(triangles, surface, part.low, part.high).corners)
    return whole


def _split(triangles: np.ndarray, max_parts: int) -> list[_Part]:
    nowhere = (np.inf,) * 3
    whole = _part(triangles, triangles, tuple(-v for v in nowhere), nowhere)
    parts = [(whole, _best_cut(triangles, whole))]
    while len(parts) < max_parts:
        i = max(range(len(parts)), key=lambda k: parts[k][1][0])
        part, (gain, axis, at) = parts[i]
        if gain <= SMALL_GAIN * whole.volume:
            break
        parts[i:i + 1] = [(half, _best_cut(triangles, half)) for half in _halves(triangles, part, axis, at)]
    return [part for part, _ in parts]


def _part(solid: np.ndarray, surface: np.ndarray, low: tuple[float, ...], high: tuple[float, ...]) -> _Part:
    """The hull of the surface and of the solid's inside: where three cuts meet there is no surface point."""
    points: np.ndarray = surface.reshape(-1, 3)
    ends = [[v for v in pair if np.isfinite(v)] for pair in zip(low, high)]
    if all(ends):
        meet = np.array([[x, y, z] for x in ends[0] for y in ends[1] for z in ends[2]])
        points = np.vstack([points, meet[_inside(solid, meet)]])
    corners, volume = _hull(points)
    return _Part(surface, low, high, corners, volume)


def _halves(solid: np.ndarray, part: _Part, axis: int, at: float) -> list[_Part]:
    below, above = cut(part.surface, axis, at)
    middle = lambda bound: bound[:axis] + (at,) + bound[axis + 1:]  # noqa: E731
    return [_part(solid, half, *bounds) for half, bounds in ((below, (part.low, middle(part.high))), (above, (middle(part.low), part.high)))
            if len(half)]


def _inside(solid: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Which points lie inside the surface, by its winding number (also sensible for a mesh with small gaps)."""
    a, b, c = np.moveaxis(solid[None] - points[:, None, None], 2, 0)
    la, lb, lc = (np.linalg.norm(v, axis=2) for v in (a, b, c))
    volume = np.einsum("pti,pti->pt", a, np.cross(b, c))
    angle = np.arctan2(volume, la * lb * lc + np.einsum("pti,pti->pt", a, b) * lc
                       + np.einsum("pti,pti->pt", b, c) * la + np.einsum("pti,pti->pt", c, a) * lb)
    inside: np.ndarray = np.abs(angle.sum(axis=1)) / (2 * np.pi) > 0.5
    return inside


def cut(triangles: np.ndarray, axis: int, at: float) -> tuple[np.ndarray, np.ndarray]:
    """The parts of the triangles below and above the plane ``axis = at``; crossing triangles are split."""
    height = triangles[:, :, axis] - at
    below, above = np.all(height <= 0, axis=1), np.all(height >= 0, axis=1)
    crossing = triangles[~below & ~above]
    height = height[~below & ~above]
    # Turn each crossing triangle so that its first corner is alone on its side of the plane.
    up = height > 0
    alone = np.where(up.sum(axis=1) == 1, up.argmax(axis=1), (~up).argmax(axis=1))
    order = (alone[:, None] + np.arange(3)) % 3
    rows = np.arange(len(crossing))[:, None]
    a, b, c = np.moveaxis(crossing[rows, order], 1, 0)
    ha, hb, hc = (height[rows, order].T)[:, :, None]
    ab, ac = a + (b - a) * ha / (ha - hb), a + (c - a) * ha / (ha - hc)
    tip = np.stack([a, ab, ac], axis=1)
    rest = np.concatenate([np.stack([ab, b, c], axis=1), np.stack([ab, c, ac], axis=1)])
    tip_up = ha[:, 0] > 0
    rest_up = np.concatenate([tip_up, tip_up])
    return (np.concatenate([triangles[below], tip[~tip_up], rest[rest_up]]),
            np.concatenate([triangles[above & ~below], tip[tip_up], rest[~rest_up]]))


def _hull(points: np.ndarray) -> tuple[np.ndarray, float]:
    from scipy.spatial import ConvexHull, QhullError

    try:
        hull: Any = ConvexHull(points)
    except (QhullError, ValueError):  # flat: kept as it is
        return np.unique(points, axis=0), 0.0
    return points[hull.vertices], float(hull.volume)


def _best_cut(solid: np.ndarray, part: _Part) -> tuple[float, int, float]:
    """(empty space removed, axis, position) of the best cut, estimated from the largest triangles and a spread of the others."""
    if part.volume == 0:
        return 0.0, 0, 0.0
    low, high = part.corners.min(axis=0), part.corners.max(axis=0)
    surface = part.surface
    if len(surface) > SAMPLE:
        size = np.linalg.norm(np.cross(surface[:, 1] - surface[:, 0], surface[:, 2] - surface[:, 0]), axis=1)
        largest = np.argpartition(size, -SAMPLE // 2)[-SAMPLE // 2:]
        surface = surface[np.union1d(largest, np.linspace(0, len(surface) - 1, SAMPLE // 2).astype(int))]
    rough = _part(solid, surface, part.low, part.high)
    halves = {(axis, share): _halves(solid, rough, axis, float(low[axis] + share * (high[axis] - low[axis])))
              for axis in range(3) for share in CUTS}
    gains = {key: rough.volume - sum(half.volume for half in both) for key, both in halves.items()}
    if max(gains.values()) <= SMALL_GAIN * rough.volume:
        # A tube loses nothing to one cut through its middle, but much to two: look one cut ahead.
        for first in range(3):
            second = (first + 1) % 3
            quarters = [q for half in halves[first, 0.5]
                        for q in _halves(solid, half, second, float((low[second] + high[second]) / 2))]
            gains[first, 0.5] = (rough.volume - sum(q.volume for q in quarters)) / 2
    axis, share = max(gains, key=lambda key: gains[key])
    return gains[axis, share], axis, float(low[axis] + share * (high[axis] - low[axis]))
