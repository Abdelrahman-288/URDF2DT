"""Numerical inverse kinematics: batched Levenberg-Marquardt with random restarts.

All restarts run together as one batch of joint vectors. Each iteration takes a damped
least-squares step; the damping is kept per restart (smaller after a step that lowers the
cost, larger after one that does not) and the new joint values are clipped to the limits.
A restart has converged when its position and rotation errors are within the tolerances.

Units: positions in metres, rotations in radians. The cost adds metres and radians directly,
so orientation and position weigh equally (see ``IKOptions.position_only`` to drop rotation).
"""

from __future__ import annotations

from dataclasses import dataclass
from math import pi

import numpy as np

from urdf2dt.batch_kinematics import dh_fk_batch, dh_pose_and_jacobian_batch
from urdf2dt.coupling import Coupling
from urdf2dt.dh.types import DHModel, JointType

TWO_PI = 2.0 * pi
# Sampling range for joints without a limit (continuous joints).
UNLIMITED_SAMPLE_RANGE = (-pi, pi)
DAMPING_MIN = 1e-6  # damping**2 must stay above float eps next to O(1) J J^T entries, or the solve can go singular
DAMPING_MAX = 1e3


@dataclass(frozen=True)
class IKOptions:
    """Solver settings. The defaults are deterministic: the same inputs give the same result."""

    restarts: int = 32
    max_iterations: int = 200
    position_tolerance: float = 1e-9  # metres
    rotation_tolerance: float = 1e-9  # radians
    distinct_tolerance: float = 1e-6  # joint-space distance (rad, m) between two solutions
    seed: int = 0
    position_only: bool = False

    def __post_init__(self) -> None:
        for name in ("restarts", "max_iterations"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        for name in ("position_tolerance", "rotation_tolerance", "distinct_tolerance"):
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or not value > 0:
                raise ValueError(f"{name} must be a positive number")
        if type(self.seed) is not int:
            raise ValueError("seed must be an integer")


@dataclass(frozen=True)
class IKResult:
    """Outcome of one inverse-kinematics request.

    ``status`` is ``"solved"`` with at least one solution, sorted by joint-space distance from
    the seed (nearest first), or ``"unreachable"`` with no solutions. For a solved result the
    errors belong to the nearest solution; for an unreachable one they belong to the closest
    attempt, so the caller can report how far the target is.
    """

    status: str
    solutions: tuple[tuple[float, ...], ...]
    distances: tuple[float, ...]
    position_error: float
    rotation_error: float
    reason: str
    closest: tuple[float, ...] | None = None  # the nearest attempt, also when the target is unreachable

    @property
    def success(self) -> bool:
        return self.status == "solved"

    @property
    def best(self) -> tuple[float, ...] | None:
        return self.solutions[0] if self.solutions else None


def check_target(target) -> np.ndarray:
    """A finite 4x4 homogeneous pose with a proper rotation block (tolerance 1e-6)."""
    pose = np.asarray(target, dtype=float)
    if pose.shape != (4, 4) or not np.all(np.isfinite(pose)):
        raise ValueError("target must be a finite 4x4 homogeneous transform")
    rotation = pose[:3, :3]
    if not np.allclose(rotation.T @ rotation, np.eye(3), atol=1e-6) or abs(np.linalg.det(rotation) - 1) > 1e-6:
        raise ValueError("target rotation must be orthonormal with determinant +1")
    if not np.allclose(pose[3], [0.0, 0.0, 0.0, 1.0], atol=1e-12):
        raise ValueError("target bottom row must be [0, 0, 0, 1]")
    return pose


def _errors(poses: np.ndarray, target: np.ndarray, position_only: bool):
    """Stacked error (N, 3 or 6), position norm and rotation angle, per configuration."""
    position = target[:3, 3] - poses[:, :3, 3]
    position_norm = np.linalg.norm(position, axis=1)
    if position_only:
        return position, position_norm, np.zeros(poses.shape[0])
    relative = target[:3, :3] @ poses[:, :3, :3].transpose(0, 2, 1)
    trace = relative[:, 0, 0] + relative[:, 1, 1] + relative[:, 2, 2]
    # vee(R - R^T) = 2 sin(angle) * axis. atan2 keeps full precision near zero angle, where
    # arccos of the trace would stall at about 1.5e-8 rad.
    vee = np.stack([relative[:, 2, 1] - relative[:, 1, 2],
                    relative[:, 0, 2] - relative[:, 2, 0],
                    relative[:, 1, 0] - relative[:, 0, 1]], axis=1)
    sin_angle = np.linalg.norm(vee, axis=1) / 2.0
    angle = np.arctan2(sin_angle, (trace - 1.0) / 2.0)
    # Scaled by angle / (2 sin(angle)), vee is the rotation vector (angle * axis).
    small = sin_angle <= 1e-12
    scale = np.where(small, 0.5, angle / (2.0 * np.where(small, 1.0, sin_angle)))
    return np.hstack([position, vee * scale[:, None]]), position_norm, angle


def _joint_delta(a: np.ndarray, b: np.ndarray, circular: np.ndarray) -> np.ndarray:
    """Difference of joint vectors; continuous joints are compared on the circle."""
    delta = a - b
    return np.where(circular, (delta + pi) % TWO_PI - pi, delta)


def solve_numeric(model: DHModel, lower, upper, target, seed, options: IKOptions,
                  coupling: Coupling | None = None) -> IKResult:
    """Find the configurations within ``lower``..``upper`` that place the tool at ``target``.

    ``lower`` and ``upper`` hold one bound per DH coordinate; ``-inf``/``inf`` mean no limit.
    ``seed`` (optional) ranks the solutions and is the first restart.
    """
    pose_target = check_target(target)
    types = tuple(row.joint_type for row in model.rows) if coupling is None else coupling.types
    count = len(types)

    def rows(values: np.ndarray) -> np.ndarray:
        return values if coupling is None else coupling.expand(values)

    low = np.asarray(lower, dtype=float)
    high = np.asarray(upper, dtype=float)
    if low.shape != (count,) or high.shape != (count,) or np.any(low > high):
        raise ValueError(f"limits must hold {count} ordered (lower, upper) pairs")
    # Only unlimited revolute joints wrap; an unlimited prismatic joint is a straight line.
    revolute = np.array([kind != JointType.PRISMATIC for kind in types])
    circular = revolute & ~np.isfinite(low) & ~np.isfinite(high)
    span_low = np.where(np.isfinite(low), low, UNLIMITED_SAMPLE_RANGE[0])
    span_high = np.where(np.isfinite(high), high, UNLIMITED_SAMPLE_RANGE[1])
    rng = np.random.default_rng(options.seed)
    starts = rng.uniform(span_low, span_high, size=(options.restarts, count))
    if seed is not None:
        reference = np.asarray(seed, dtype=float)
        if reference.shape != (count,) or not np.all(np.isfinite(reference)):
            raise ValueError(f"seed must be {count} finite joint values")
        starts[0] = np.clip(reference, low, high)
    else:
        reference = (span_low + span_high) / 2.0

    q = np.clip(starts, low, high)
    dimensions = 3 if options.position_only else 6
    damping: np.ndarray = np.full(options.restarts, 1e-3)
    identity = np.eye(dimensions)
    poses = dh_fk_batch(model, rows(q))
    error, position_norm, angle = _errors(poses, pose_target, options.position_only)
    cost = np.sum(error ** 2, axis=1)
    for _ in range(options.max_iterations):
        converged = (position_norm <= options.position_tolerance) & (angle <= options.rotation_tolerance)
        if np.all(converged):
            break
        _, jacobian_full = dh_pose_and_jacobian_batch(model, rows(q))
        if coupling is not None:
            jacobian_full = jacobian_full @ coupling.matrix
        jacobian = jacobian_full[:, :dimensions, :]
        system = jacobian @ jacobian.transpose(0, 2, 1) + (damping ** 2)[:, None, None] * identity
        multiplier = np.linalg.solve(system, error[:, :, None])[:, :, 0]
        step = np.einsum("rkn,rk->rn", jacobian, multiplier)
        candidate = np.clip(q + step, low, high)
        candidate_poses = dh_fk_batch(model, rows(candidate))
        candidate_error, candidate_position, candidate_angle = _errors(
            candidate_poses, pose_target, options.position_only)
        candidate_cost = np.sum(candidate_error ** 2, axis=1)
        accept = candidate_cost < cost
        q = np.where(accept[:, None], candidate, q)
        poses = np.where(accept[:, None, None], candidate_poses, poses)
        error = np.where(accept[:, None], candidate_error, error)
        position_norm = np.where(accept, candidate_position, position_norm)
        angle = np.where(accept, candidate_angle, angle)
        cost = np.where(accept, candidate_cost, cost)
        damping = np.clip(np.where(accept, damping / 3.0, damping * 4.0), DAMPING_MIN, DAMPING_MAX)

    converged = (position_norm <= options.position_tolerance) & (angle <= options.rotation_tolerance)
    if not np.any(converged):
        closest = int(np.argmin(position_norm + angle))
        return IKResult(
            status="unreachable", solutions=(), distances=(),
            position_error=float(position_norm[closest]), rotation_error=float(angle[closest]),
            reason=(f"no pose within tolerance after {options.restarts} restarts "
                    f"(closest: {position_norm[closest]:.3g} m, {angle[closest]:.3g} rad); "
                    "the target may be outside the reachable workspace or the joint limits"),
            closest=tuple(float(v) for v in q[closest]),
        )

    # A revolute joint at q and q + 2*pi*k is the same physical pose: move each solution to the
    # turn nearest the reference that the limits allow, and treat such twins as one solution.
    found = q[converged]
    nearest = found + np.round((reference - found) / TWO_PI) * TWO_PI
    allowed = revolute & (nearest >= low) & (nearest <= high)
    wrapped = np.where(allowed, nearest, found)
    distances = np.linalg.norm(wrapped - reference, axis=1)
    order = np.argsort(distances, kind="stable")
    kept: list[int] = []
    for index in order:
        if all(np.linalg.norm(_joint_delta(wrapped[index], wrapped[other], revolute)) > options.distinct_tolerance
               for other in kept):
            kept.append(int(index))
    solved_positions = position_norm[converged]
    solved_angles = angle[converged]
    first = order[0]
    return IKResult(
        status="solved",
        solutions=tuple(tuple(float(v) for v in wrapped[i]) for i in kept),
        distances=tuple(float(distances[i]) for i in kept),
        position_error=float(solved_positions[first]),
        rotation_error=float(solved_angles[first]),
        reason=f"{len(kept)} distinct solution(s)",
        closest=tuple(float(v) for v in wrapped[first]),
    )
