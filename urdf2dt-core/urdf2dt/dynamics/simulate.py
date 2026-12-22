"""Let the robot move by itself: rigid-body motion over time, with joint limits as hard stops.

Classic fourth-order Runge-Kutta on the app's own forward dynamics. No friction inside the joints (only
the damping the caller gives), no contact with the floor or between links, no motor model.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

MODES = ("free", "hold")


@dataclass(frozen=True)
class Simulation:
    t: np.ndarray
    q: np.ndarray
    qd: np.ndarray
    tau: np.ndarray       # motor torque at each sample
    kinetic: np.ndarray   # J
    stopped: str | None   # why it ended early


def simulate(robot: Any, q0: Sequence[float], *, mode: str = "free", target: Sequence[float] | None = None,
             seconds: float = 2.0, step: float = 0.005, damping: float = 0.0, stiffness: float = 25.0) -> Simulation:
    """``free``: motors off. ``hold``: motors pull towards ``target`` (computed torque, critically damped)."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")
    if not 0 < seconds <= 20 or not 1e-4 <= step <= 0.02 or damping < 0 or not 0 < stiffness <= 1000:
        raise ValueError("seconds must be 0 to 20, step 0.0001 to 0.02, damping 0 or more, stiffness 0 to 1000")
    n = robot.dof
    q = np.asarray(q0, dtype=float).copy()
    goal = q.copy() if target is None else np.asarray(target, dtype=float)
    if q.shape != (n,) or goal.shape != (n,):
        raise ValueError(f"q and target need {n} values")
    lower, upper = robot.joint_limits
    q = np.clip(q, lower, upper)
    qd = np.zeros(n)
    zero = np.zeros(n)

    def motors(q: np.ndarray, qd: np.ndarray, mass: np.ndarray, bias: np.ndarray) -> np.ndarray:
        return mass @ (stiffness * (goal - q) - 2 * np.sqrt(stiffness) * qd) + bias if mode == "hold" else zero

    def rates(q: np.ndarray, qd: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        mass = robot.mass_matrix(q)
        bias = robot.inverse_dynamics(q, qd, zero)
        torque = motors(q, qd, mass, bias)
        load = torque - bias - damping * qd
        moving = np.ones(n, dtype=bool)
        for _ in range(n + 1):  # a joint pushed against its stop stays there while the others move
            qdd = np.zeros(n)
            qdd[moving] = np.linalg.solve(mass[np.ix_(moving, moving)], load[moving])
            held = moving & (((q <= lower) & (qdd < 0)) | ((q >= upper) & (qdd > 0)))
            if not held.any():
                break
            moving &= ~held
        return qdd, torque, mass

    count = max(1, int(round(seconds / step)))
    rows = []
    stopped = None
    for i in range(count + 1):
        try:
            a1, torque, mass = rates(q, qd)
            rows.append((i * step, q.copy(), qd.copy(), torque, 0.5 * qd @ mass @ qd))
            if i == count:
                break
            h = step
            a2, *_ = rates(q + h / 2 * qd, qd + h / 2 * a1)
            a3, *_ = rates(q + h / 2 * qd + h * h / 4 * a1, qd + h / 2 * a2)
            a4, *_ = rates(q + h * qd + h * h / 2 * a2, qd + h * a3)
        except np.linalg.LinAlgError:
            if not rows:
                raise
            stopped = "The mass matrix became singular."
            break
        q = q + h * qd + h * h / 6 * (a1 + a2 + a3)
        qd = qd + h / 6 * (a1 + 2 * a2 + 2 * a3 + a4)
        if not np.all(np.isfinite(q)) or np.abs(qd).max() > 1e4:
            stopped = "The motion became too fast to follow with this step; the masses in the file may be too small."
            break
        qd = np.where(((q < lower) & (qd < 0)) | ((q > upper) & (qd > 0)), 0.0, qd)
        q = np.clip(q, lower, upper)
    t, qs, qds, taus, energy = zip(*rows)
    return Simulation(np.array(t), np.array(qs), np.array(qds), np.array(taus), np.array(energy), stopped)
