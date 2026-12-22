"""What the arm can carry at rest: gravity torque of the arm plus a weight at the tool, against the motor limits.

Static only: starting, stopping and moving fast need torque on top of this (Motion shows that part).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

GRAVITY = 9.81


@dataclass(frozen=True)
class Payload:
    limits: np.ndarray           # motor limit of each joint, N m or N; inf where the file gives none
    own: np.ndarray              # largest torque needed for the arm alone
    loaded: np.ndarray           # the same with the weight
    share_over: np.ndarray       # share of the poses in which the joint would need more than its limit
    here: np.ndarray             # torque with the weight at the pose that was asked about
    max_here_kg: float           # heaviest weight every motor holds at that pose; inf without limits
    max_everywhere_kg: float     # the same over all sampled poses; 0 when a motor cannot even hold the arm


def torques(robot: Any, q: Sequence[float], offset: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(gravity torque of the arm, extra torque for each kg at ``offset`` in the tool frame)."""
    J, T = robot.jacobian(q), robot.fk(q)
    arm = T[:3, :3] @ offset
    up = J[2] + J[3] * arm[1] - J[4] * arm[0]  # vertical speed of the weight for each joint speed
    return np.asarray(robot.gravity(q), dtype=float), up * GRAVITY


def payload(robot: Any, q: Sequence[float], mass_kg: float, offset_m: Sequence[float] = (0.0, 0.0, 0.0), *,
            count: int = 1500, seed: int = 0) -> Payload:
    if not np.isfinite(mass_kg) or mass_kg < 0:
        raise ValueError("the weight must be zero or more")
    offset = np.asarray(offset_m, dtype=float)
    if offset.shape != (3,) or not np.all(np.isfinite(offset)):
        raise ValueError("the position of the weight needs three finite values")
    limits = robot.effort_limits()
    lower, upper = robot.joint_limits
    low, high = np.where(np.isfinite(lower), lower, -np.pi), np.where(np.isfinite(upper), upper, np.pi)
    poses = np.vstack([np.asarray(q, dtype=float), np.random.default_rng(seed).uniform(low, high, (count, robot.dof))])
    pairs = [torques(robot, pose, offset) for pose in poses]
    own, each = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
    loaded = own + mass_kg * each
    heaviest = np.array([_heaviest(g, e, limits) for g, e in zip(own, each)])
    return Payload(limits, np.abs(own).max(axis=0), np.abs(loaded).max(axis=0), (np.abs(loaded) > limits).mean(axis=0),
                   loaded[0], float(heaviest[0]), float(heaviest.min()))


def _heaviest(own: np.ndarray, each: np.ndarray, limits: np.ndarray) -> float:
    """Largest m >= 0 with |own + m * each| <= limits for every joint."""
    if np.any(np.abs(own) > limits):
        return 0.0
    felt = np.abs(each) > 1e-9
    room = np.where(each > 0, limits - own, limits + own)
    return float((room[felt] / np.abs(each[felt])).min()) if felt.any() else float("inf")


def summary(robot: Any, *, count: int = 1500, seed: int = 0) -> dict[str, Any]:
    """The figures used to compare two arms."""
    lower, upper = robot.joint_limits
    low, high = np.where(np.isfinite(lower), lower, -np.pi), np.where(np.isfinite(upper), upper, np.pi)
    poses = np.random.default_rng(seed).uniform(low, high, (count, robot.dof))
    speeds = robot.velocity_limits()
    ways = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], dtype=float)
    ways /= np.linalg.norm(ways, axis=1)[:, None]
    # Along one direction the fastest is every joint at full speed the helpful way.
    fastest = max(float((np.abs(ways @ robot.jacobian(q)[:3]) @ speeds).max()) for q in poses[:500]) if np.all(np.isfinite(speeds)) else None
    path = robot.tree.path(robot.chain.base_link, robot.chain.tip_link)
    masses = [robot.tree.inertia_of(link) for link in [robot.chain.base_link, *(j.child for j in path)]]
    held = payload(robot, poses[0], 0.0, count=count, seed=seed)
    reach = robot.sample_workspace(20_000, seed=seed).points
    return {"reach_m": float(np.linalg.norm(reach, axis=1).max()), "mass_kg": sum(m.mass for m in masses if m is not None),
            "tool_speed_m_s": fastest,
            "payload_kg": held.max_everywhere_kg if np.all(np.isfinite(held.limits)) else None,
            "speed": speeds, "effort": held.limits, "own_torque": held.own, "lower": lower, "upper": upper}
