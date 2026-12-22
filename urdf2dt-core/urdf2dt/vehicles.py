"""Textbook models of robots that are not arms: a wheeled base, a quadrotor and an underwater vehicle.

Experimental. The numbers come from the parameters given here, not from a URDF, and nothing has been
compared with a real vehicle. Units are SI; z points up.
"""

from __future__ import annotations

from typing import Any, Callable

import numpy as np

GRAVITY = 9.81
WATER = 1000.0

PARAMETERS: dict[str, dict[str, tuple[str, float, float, float]]] = {  # name: (label, default, least, most)
    "wheeled": {
        "wheel_radius": ("Wheel radius (m)", 0.1, 0.005, 2), "track": ("Distance between wheels (m)", 0.4, 0.02, 5),
        "left": ("Left wheel speed (rad/s)", 5, -100, 100), "right": ("Right wheel speed (rad/s)", 6, -100, 100)},
    "drone": {
        "mass": ("Mass (kg)", 1.2, 0.02, 100), "arm": ("Arm length (m)", 0.2, 0.02, 3),
        "ixx": ("Inertia about x and y (kg m²)", 0.012, 1e-6, 50), "izz": ("Inertia about z (kg m²)", 0.022, 1e-6, 50),
        "max_thrust": ("Largest thrust per rotor (N)", 7, 0.01, 1000),
        "x": ("Fly to x (m)", 1, -100, 100), "y": ("Fly to y (m)", 0.5, -100, 100), "z": ("Fly to z (m)", 1.5, -100, 100)},
    "underwater": {
        "mass": ("Mass (kg)", 11, 0.1, 5000), "volume": ("Volume (litres)", 11.2, 0.1, 5000),
        "added": ("Water moved along (share of mass)", 0.6, 0, 3), "drag": ("Drag area × coefficient (m²)", 0.12, 0, 20),
        "thrust_x": ("Forward thrust (N)", 20, -2000, 2000), "thrust_z": ("Upward thrust (N)", 0, -2000, 2000)},
}


def run_vehicle(kind: str, parameters: dict[str, float], seconds: float = 5.0, samples: int = 200) -> dict[str, Any]:
    """Time series and a one-line summary. Unknown or out-of-range parameters raise ValueError."""
    if kind not in PARAMETERS:
        raise ValueError(f"kind must be one of {', '.join(PARAMETERS)}")
    if not 0 < seconds <= 120:
        raise ValueError("seconds must be above 0 and at most 120")
    known = PARAMETERS[kind]
    if unknown := set(parameters) - set(known):
        raise ValueError(f"unknown parameter: {', '.join(sorted(unknown))}")
    p = {name: float(parameters.get(name, spec[1])) for name, spec in known.items()}
    for name, value in p.items():
        label, _, least, most = known[name]
        if not least <= value <= most:
            raise ValueError(f"{label} must be between {least:g} and {most:g}")
    t = np.linspace(0, seconds, samples)
    return {"wheeled": _wheeled, "drone": _drone, "underwater": _underwater}[kind](p, t)


def _follow(rate: Callable[[np.ndarray], np.ndarray], state: np.ndarray, t: np.ndarray, step: float) -> np.ndarray:
    """Runge-Kutta 4 from sample to sample, in steps of at most ``step`` seconds."""
    rows = [state]
    for a, b in zip(t[:-1], t[1:]):
        count = max(1, int(np.ceil((b - a) / step)))
        h = (b - a) / count
        for _ in range(count):
            k1 = rate(state)
            k2 = rate(state + h / 2 * k1)
            k3 = rate(state + h / 2 * k2)
            k4 = rate(state + h * k3)
            state = state + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        rows.append(state)
    return np.array(rows)


def _wheeled(p: dict[str, float], t: np.ndarray) -> dict[str, Any]:
    """Two driven wheels rolling without slip: an exact arc."""
    forward = p["wheel_radius"] * (p["right"] + p["left"]) / 2
    turn = p["wheel_radius"] * (p["right"] - p["left"]) / p["track"]
    heading = turn * t
    if abs(turn) < 1e-12:
        x, y = forward * t, np.zeros_like(t)
        shape = "a straight line"
    else:
        x, y = forward / turn * np.sin(heading), forward / turn * (1 - np.cos(heading))
        shape = f"a circle of radius {abs(forward / turn):.3g} m"
    return _result(t, {"x (m)": x, "y (m)": y, "heading (rad)": heading}, np.c_[x, y, np.zeros_like(t)],
                   f"Rolls at {forward:.3g} m/s along {shape}.")


def _drone(p: dict[str, float], t: np.ndarray) -> dict[str, Any]:
    """Four rotors in a plus shape, small-angle attitude control towards a point. Torque ratio 0.016 m."""
    goal = np.array([p["x"], p["y"], p["z"]])
    inertia = np.array([p["ixx"], p["ixx"], p["izz"]])
    arm, ratio = p["arm"], 0.016
    mix = np.array([[1, 1, 1, 1], [0, arm, 0, -arm], [-arm, 0, arm, 0], [ratio, -ratio, ratio, -ratio]], dtype=float)
    unmix = np.linalg.inv(mix)

    def rotors(state: np.ndarray) -> np.ndarray:
        pos, vel, (roll, pitch, yaw), spin = state[:3], state[3:6], state[6:9], state[9:]
        wanted = np.clip(1.5 * (goal - pos) - 2.4 * vel, -4, 4)
        lift = p["mass"] * (GRAVITY + wanted[2]) / max(np.cos(roll) * np.cos(pitch), 0.3)
        tilt = np.array([-wanted[1] / GRAVITY, wanted[0] / GRAVITY, 0.0])
        moment = inertia * (60 * (tilt - [roll, pitch, yaw]) - 14 * spin)
        return np.clip(unmix @ [lift, *moment], 0, p["max_thrust"])

    def rate(state: np.ndarray) -> np.ndarray:
        (roll, pitch, yaw), spin = state[6:9], state[9:]
        thrust, *moment = mix @ rotors(state)
        cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
        up = np.array([cy * sp * cr + sy * sr, sy * sp * cr - cy * sr, cp * cr])
        turning = np.array([spin[0] + (spin[1] * sr + spin[2] * cr) * np.tan(pitch), spin[1] * cr - spin[2] * sr,
                            (spin[1] * sr + spin[2] * cr) / cp])
        return np.concatenate([state[3:6], up * thrust / p["mass"] - [0, 0, GRAVITY], turning,
                               (np.array(moment) - np.cross(spin, inertia * spin)) / inertia])

    states = _follow(rate, np.zeros(12), t, 0.005)
    if not np.all(np.isfinite(states)):
        raise ValueError("the drone tumbled: its rotors are too weak or its inertia too small for this move")
    forces = np.array([rotors(s) for s in states])
    miss = float(np.linalg.norm(states[-1, :3] - goal))
    ceiling = 4 * p["max_thrust"] / (p["mass"] * GRAVITY)
    text = (f"Too heavy to take off: the rotors lift {ceiling:.2f} times its weight." if ceiling <= 1 else
            f"{miss:.3g} m from the target at the end; the rotors can lift {ceiling:.2g} times its weight.")
    return _result(t, {"x (m)": states[:, 0], "y (m)": states[:, 1], "z (m)": states[:, 2],
                       "roll (rad)": states[:, 6], "pitch (rad)": states[:, 7],
                       "largest rotor thrust (N)": forces.max(axis=1)}, states[:, :3], text)


def _underwater(p: dict[str, float], t: np.ndarray) -> dict[str, Any]:
    """Point mass with buoyancy, added mass and quadratic drag; it keeps itself level."""
    mass = p["mass"] * (1 + p["added"])
    lift = (WATER * p["volume"] / 1000 - p["mass"]) * GRAVITY
    push = np.array([p["thrust_x"], p["thrust_z"] + lift])

    def rate(state: np.ndarray) -> np.ndarray:
        speed = state[2:]
        return np.concatenate([speed, (push - 0.5 * WATER * p["drag"] * np.abs(speed) * speed) / mass])

    states = _follow(rate, np.zeros(4), t, 0.02)
    floats = "floats up" if lift > 1e-9 else "sinks" if lift < -1e-9 else "stays level"
    return _result(t, {"x (m)": states[:, 0], "z (m)": states[:, 1], "forward speed (m/s)": states[:, 2],
                       "upward speed (m/s)": states[:, 3]}, np.c_[states[:, 0], np.zeros_like(t), states[:, 1]],
                   f"With the thrusters off it {floats} ({abs(lift):.3g} N); it reaches {states[-1, 2]:.3g} m/s forward.")


def _result(t: np.ndarray, series: dict[str, np.ndarray], path: np.ndarray, summary: str) -> dict[str, Any]:
    return {"t": t.tolist(), "series": {k: v.tolist() for k, v in series.items()}, "path_m": path.tolist(), "summary": summary}
