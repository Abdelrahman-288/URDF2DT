"""Motion between saved poses, and planning a way round a collision.

Three kinds of path: stop at every pose, pass smoothly through them, or move the tool in straight lines.
Stopping: between two poses every joint follows the same quintic curve from rest to rest, so the tool starts and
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


def limits_for(robot: Any, speed: float = 1.0, *, turn_acceleration: float = DEFAULT_TURN_ACCELERATION,
               slide_acceleration: float = DEFAULT_ACCELERATION[JointType.PRISMATIC]) -> tuple[np.ndarray, np.ndarray]:
    """(speed, acceleration) limit of each joint, scaled by ``speed`` in (0, 1]."""
    if not 0 < speed <= 1:
        raise ValueError("speed must be above 0 and at most 1")
    fallback = np.array([DEFAULT_SPEED.get(k, DEFAULT_TURN_SPEED) for k in robot.joint_types])
    given = robot.velocity_limits()
    fastest = np.where(np.isfinite(given), given, fallback)
    if turn_acceleration <= 0 or slide_acceleration <= 0:
        raise ValueError("the acceleration must be above zero")
    return fastest * speed, np.array([slide_acceleration if k == JointType.PRISMATIC else turn_acceleration for k in robot.joint_types]) * speed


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


def _rest_to_rest(path: Any, fastest: np.ndarray, acceleration: np.ndarray, rate: float, max_samples: int) -> tuple[np.ndarray, ...]:
    """Time the curve ``path(u, order)``, u from 0 to 1, with one quintic from rest to rest: (t, q, qd, qdd, u)."""
    fine = np.linspace(0, 1, 2000)[:, None]
    along = lambda u: (10 * u**3 - 15 * u**4 + 6 * u**5, 30 * u**2 - 60 * u**3 + 30 * u**4, 60 * u - 180 * u**2 + 120 * u**3)  # noqa: E731
    s, ds, dds = along(fine)
    first = path(s[:, 0], 1)
    duration = max(float((np.abs(first * ds) / fastest).max()),
                   float(np.sqrt((np.abs(path(s[:, 0], 2) * ds**2 + first * dds) / acceleration).max())))
    if duration <= 0:
        raise ValueError("the poses are all the same: there is no motion")
    u = np.linspace(0, 1, max(2, int(np.ceil(duration * min(rate, max_samples / duration))) + 1))[:, None]
    s, ds, dds = along(u)
    first = path(s[:, 0], 1)
    return (u[:, 0] * duration, path(s[:, 0], 0), first * ds / duration, (path(s[:, 0], 2) * ds**2 + first * dds) / duration**2, s[:, 0])


def smooth_trajectory(poses: Sequence[Sequence[float]], fastest: np.ndarray, acceleration: np.ndarray, *,
                      rate: float = 50.0, max_samples: int = 3000) -> Trajectory:
    """Through ``poses`` without stopping: a cubic spline, with rest only at the two ends."""
    from scipy.interpolate import CubicSpline  # type: ignore[import-untyped]

    points = np.asarray(poses, dtype=float)
    points = points[np.r_[True, np.any(np.diff(points, axis=0) != 0, axis=1)]]
    if len(points) < 3:
        return trajectory(poses, fastest, acceleration, rate=rate, max_samples=max_samples)
    steps = (np.abs(np.diff(points, axis=0)) / fastest).max(axis=1)
    knots = np.r_[0, np.cumsum(np.sqrt(steps))]  # centripetal spacing: no loops where poses are close together
    knots /= knots[-1]
    t, q, qd, qdd, s = _rest_to_rest(CubicSpline(knots, points), fastest, acceleration, rate, max_samples)
    return Trajectory(t, q, qd, qdd, tuple(float(v) for v in np.interp(knots, s, t)))


def straight_trajectory(robot: Any, poses: Sequence[Sequence[float]], fastest: np.ndarray, acceleration: np.ndarray, *,
                        rate: float = 50.0, max_samples: int = 3000) -> Trajectory:
    """The tool goes in a straight line from pose to pose, turning evenly, and stops at each.

    With 6 joints or more the tool also takes the orientation of each pose. The arm may arrive at a pose
    with other joint values than the saved ones; the next line starts from where it is.
    """
    from scipy.interpolate import CubicSpline
    from scipy.spatial.transform import Rotation, Slerp

    from urdf2dt.ik import IKOptions

    options = IKOptions(position_only=robot.dof < 6, restarts=1, max_iterations=80, position_tolerance=1e-7, rotation_tolerance=1e-7)
    rows: list[tuple[np.ndarray, ...]] = []
    here, start, times = np.asarray(poses[0], dtype=float), 0.0, [0.0]
    for number, goal in enumerate(poses[1:], 2):
        A, B = robot.fk(here), robot.fk(goal)
        turn = Slerp([0, 1], Rotation.from_matrix([A[:3, :3], B[:3, :3]]))
        length = float(np.linalg.norm(B[:3, 3] - A[:3, 3]))
        angle = float((Rotation.from_matrix(A[:3, :3]).inv() * Rotation.from_matrix(B[:3, :3])).magnitude())
        count = int(np.clip(np.ceil(max(length / 0.01, angle / 0.04)), 8, 300))
        if length < 1e-9 and (angle < 1e-9 or robot.dof < 6):
            times.append(start)
            continue
        line = [here]
        for u in np.linspace(0, 1, count + 1)[1:]:
            target = np.eye(4)
            target[:3, :3], target[:3, 3] = turn(u).as_matrix(), A[:3, 3] + u * (B[:3, 3] - A[:3, 3])
            found = robot.ik(target, seed=line[-1], options=options)
            if not found.success or np.abs(np.asarray(found.solutions[0]) - line[-1]).max() > 0.35:
                raise ValueError(f"the tool cannot go in a straight line to pose {number}: {u:.0%} of the way there it would "
                                 "leave the arm's reach or limits, or pass a singular pose. Let the joints move freely, or add a pose between.")
            line.append(np.asarray(found.solutions[0], dtype=float))
        t, q, qd, qdd, _ = _rest_to_rest(CubicSpline(np.linspace(0, 1, count + 1), np.array(line)), fastest, acceleration, rate,
                                         max_samples // (len(poses) - 1))
        first = 1 if rows else 0
        rows.append((start + t[first:], q[first:], qd[first:], qdd[first:]))
        start += float(t[-1])
        times.append(start)
        here = line[-1]
    if not rows:
        raise ValueError("the tool is at the same place in every pose: there is no line to follow")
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
