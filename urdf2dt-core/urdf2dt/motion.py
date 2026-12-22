"""Motion between saved poses, and planning a way round a collision.

Between two poses every joint follows the same quintic curve from rest to rest, so the tool starts and
stops smoothly and no joint leaves the range between its two values. The time of each segment is the
shortest that keeps every joint under its speed and acceleration limits.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Sequence

import numpy as np

from urdf2dt.dh.types import JointType

PEAK_SPEED = 15 / 8  # of the quintic, for a unit move in unit time
PEAK_ACCELERATION = 10 / np.sqrt(3)
# Used where the URDF gives no speed, and always for acceleration, which URDF cannot give.
DEFAULT_SPEED = {JointType.PRISMATIC: 0.25}       # m/s; rad/s below for every other joint
DEFAULT_TURN_SPEED = 1.0
DEFAULT_ACCELERATION = {JointType.PRISMATIC: 1.0}  # m/s^2
DEFAULT_TURN_ACCELERATION = 3.0


@dataclass(frozen=True)
class Trajectory:
    t: np.ndarray    # (N,)
    q: np.ndarray    # (N, dof)
    qd: np.ndarray
    qdd: np.ndarray
    waypoint_times: tuple[float, ...]


def limits_for(robot: Any, speed: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """(speed, acceleration) limit of each joint, scaled by ``speed`` in (0, 1]."""
    if not 0 < speed <= 1:
        raise ValueError("speed must be above 0 and at most 1")
    fallback = np.array([DEFAULT_SPEED.get(k, DEFAULT_TURN_SPEED) for k in robot.joint_types])
    given = robot.velocity_limits()
    fastest = np.where(np.isfinite(given), given, fallback)
    return fastest * speed, np.array([DEFAULT_ACCELERATION.get(k, DEFAULT_TURN_ACCELERATION) for k in robot.joint_types]) * speed


def trajectory(poses: Sequence[Sequence[float]], fastest: np.ndarray, acceleration: np.ndarray, *,
               rate: float = 50.0, max_samples: int = 3000) -> Trajectory:
    """Rest-to-rest motion through ``poses``, sampled about ``rate`` times a second."""
    points = np.asarray(poses, dtype=float)
    if points.ndim != 2 or len(points) < 2 or not np.all(np.isfinite(points)):
        raise ValueError("a motion needs at least two poses of finite joint values")
    steps = np.abs(np.diff(points, axis=0))
    durations = np.maximum((PEAK_SPEED * steps / fastest).max(axis=1), np.sqrt((PEAK_ACCELERATION * steps / acceleration).max(axis=1)))
    if durations.sum() <= 0:
        raise ValueError("the poses are all the same: there is no motion")
    rate = min(rate, max_samples / durations.sum())
    rows: list[tuple[np.ndarray, ...]] = []
    start = 0.0
    times = [0.0]
    for a, b, duration in zip(points[:-1], points[1:], durations):
        if duration > 0:
            u = np.linspace(0, 1, max(2, int(np.ceil(duration * rate)) + 1))[0 if not rows else 1:, None]
            move = b - a
            rows.append((start + u[:, 0] * duration, a + move * (10 * u**3 - 15 * u**4 + 6 * u**5),
                         move * (30 * u**2 - 60 * u**3 + 30 * u**4) / duration,
                         move * (60 * u - 180 * u**2 + 120 * u**3) / duration**2))
            start += float(duration)
        times.append(start)
    t, q, qd, qdd = (np.concatenate(column) for column in zip(*rows))
    return Trajectory(t, q, qd, qdd, tuple(times))


def plan(start: Sequence[float], goal: Sequence[float], lower: np.ndarray, upper: np.ndarray,
         free: Callable[[np.ndarray], bool], *, seed: int = 0, step: float = 0.05, reach: float = 0.5,
         seconds: float = 10.0) -> list[np.ndarray] | None:
    """Poses from ``start`` to ``goal`` with every straight joint move between them collision free.

    RRT-Connect, then random shortcuts. None when no way was found in time, which does not prove there
    is none. Moves are checked every ``step`` rad or m, so a thinner obstacle could be missed.
    """
    a, b = np.asarray(start, dtype=float), np.asarray(goal, dtype=float)
    for name, pose in (("start", a), ("goal", b)):
        if not free(pose):
            raise ValueError(f"the {name} pose is already in collision")
    deadline = time.monotonic() + seconds
    rng = np.random.default_rng(seed)
    low, high = np.where(np.isfinite(lower), lower, -np.pi), np.where(np.isfinite(upper), upper, np.pi)
    low, high = np.minimum(low, np.minimum(a, b)), np.maximum(high, np.maximum(a, b))

    def clear(p: np.ndarray, r: np.ndarray) -> bool:
        count = max(1, int(np.ceil(np.abs(r - p).max() / step)))
        return all(free(p + (r - p) * i / count) for i in range(1, count + 1))

    if clear(a, b):
        return [a, b]
    trees: list[tuple[list[np.ndarray], list[int]]] = [([a], [-1]), ([b], [-1])]

    def extend(tree: tuple[list[np.ndarray], list[int]], target: np.ndarray) -> np.ndarray | None:
        nodes, parents = tree
        nearest = int(np.argmin(np.linalg.norm(np.array(nodes) - target, axis=1)))
        move = target - nodes[nearest]
        length = float(np.linalg.norm(move))
        new = target if length <= reach else nodes[nearest] + move * reach / length
        if length == 0 or not clear(nodes[nearest], new):
            return None
        nodes.append(new)
        parents.append(nearest)
        return new

    def branch(tree: tuple[list[np.ndarray], list[int]]) -> list[np.ndarray]:
        nodes, parents = tree
        path, i = [], len(nodes) - 1
        while i >= 0:
            path.append(nodes[i])
            i = parents[i]
        return path

    path: list[np.ndarray] | None = None
    turn = 0
    while path is None and time.monotonic() < deadline:
        new = extend(trees[turn], rng.uniform(low, high))
        while new is not None and time.monotonic() < deadline:
            other = extend(trees[1 - turn], new)
            if other is None:
                break
            if np.array_equal(other, new):
                first, second = branch(trees[0])[::-1], branch(trees[1])
                path = first + second[1:]
                break
        turn = 1 - turn
    if path is None:
        return None
    for _ in range(150):
        if len(path) < 3 or time.monotonic() > deadline:
            break
        i, k = sorted(rng.choice(len(path), 2, replace=False))
        if k - i > 1 and clear(path[i], path[k]):
            path = path[:i + 1] + path[k:]
    return path
