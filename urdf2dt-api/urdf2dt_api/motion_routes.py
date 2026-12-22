"""Routes for checks at a pose, motion, planning, simulation, balance, vehicles and exports. SI units."""

from __future__ import annotations

import base64
import csv
import io
import re
from typing import Any, Callable

import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

from urdf2dt import Robot
from urdf2dt.analysis.collision import CollisionChecker, Contact
from urdf2dt.dh.types import JointType

NEAR = 0.01  # metres: closer than this is worth a warning


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CheckRequest(_Body):
    q: list[float]
    floor_m: float | None = None  # height of the floor in the base frame; none when absent


class MotionRequest(_Body):
    poses: list[list[float]] = Field(min_length=2, max_length=50)
    speed: float = Field(0.5, gt=0, le=1)
    floor_m: float | None = None
    avoid: bool = False  # plan a way round collisions instead of moving straight between the poses


class SimulateRequest(_Body):
    q: list[float]
    mode: str = Field("free", pattern="^(free|hold)$")
    target: list[float] | None = None
    seconds: float = Field(2.0, gt=0, le=10)
    damping: float = Field(0.0, ge=0, le=1e4)


class VehicleRequest(_Body):
    kind: str
    parameters: dict[str, float] = {}
    seconds: float = Field(5.0, gt=0, le=60)


class ExportRequest(_Body):
    kind: str = Field(pattern="^(mujoco|matlab|python|csv|urdf)$")


def _contacts(found: list[Contact]) -> list[dict[str, Any]]:
    return [{"a": c.a, "b": c.b, "distance_m": c.distance_m, "touching": c.distance_m <= 1e-4} for c in found]


def add_motion_routes(app: FastAPI, robot_of: Callable[[str], Robot]) -> None:
    checkers: dict[tuple[str, float | None], CollisionChecker] = {}

    def checker(rid: str, robot: Robot, floor: float | None) -> CollisionChecker:
        key = (rid, floor)
        if key not in checkers:
            checkers[key] = CollisionChecker(robot.tree, robot.tree_pose(), floor)
        return checkers[key]

    def pose(robot: Robot, values: list[float]) -> np.ndarray:
        q = np.asarray(values, dtype=float)
        if q.shape != (robot.dof,) or not np.all(np.isfinite(q)):
            raise ValueError(f"a pose needs {robot.dof} finite values")
        return q

    @app.post("/api/robots/{rid}/check")
    def check(rid: str, body: CheckRequest) -> dict[str, Any]:
        robot = robot_of(rid)
        q = pose(robot, body.q)
        lower, upper = robot.joint_limits
        near = []
        for i, name in enumerate(robot.joint_names):
            room = min(q[i] - lower[i], upper[i] - q[i])
            if np.isfinite(room) and room < 0.02 * (upper[i] - lower[i]):
                near.append({"joint": name, "room": max(float(room), 0.0), "outside": bool(room < -1e-9)})
        shape = robot.manipulability(q)
        found = checker(rid, robot, body.floor_m)
        return {"contacts": _contacts(found.near(q, NEAR)), "near_limits": near, "singular": shape.singular,
                "smallest_singular_value": shape.smallest_singular_value,
                "links_without_shape": list(found.unchecked), "links_with_shape": len(found.links),
                "always_touching": [list(p) for p in found.ignored], "units": {"distance": "m", "room": "rad or m"}}

    @app.post("/api/robots/{rid}/motion")
    def motion(rid: str, body: MotionRequest) -> dict[str, Any]:
        from urdf2dt.motion import limits_for, plan, trajectory

        robot = robot_of(rid)
        poses = [pose(robot, p) for p in body.poses]
        lower, upper = robot.joint_limits
        for number, q in enumerate(poses, 1):
            if np.any(q < lower - 1e-9) or np.any(q > upper + 1e-9):
                raise ValueError(f"pose {number} is outside the joint limits")
        found = checker(rid, robot, body.floor_m)
        if body.avoid:
            way = [poses[0]]
            for number, (a, b) in enumerate(zip(poses[:-1], poses[1:]), 1):
                part = plan(a, b, lower, upper, found.free)
                if part is None:
                    raise ValueError(f"no way round the collisions was found from pose {number} to pose {number + 1} in 10 seconds")
                way += part[1:]
            poses = way
        path = trajectory(poses, *limits_for(robot, body.speed))
        # Torque and collisions at up to 400 of the samples: enough to see, quick to compute.
        picked = np.unique(np.linspace(0, len(path.t) - 1, min(len(path.t), 400)).astype(int))
        torque = [robot.inverse_dynamics(path.q[i], path.qd[i], path.qdd[i]).tolist() for i in picked]
        touching = [(float(path.t[i]), contact) for i in picked for contact in found.near(path.q[i])]
        first: dict[tuple[str, str], tuple[float, Contact]] = {}
        for t, contact in touching:
            first.setdefault((contact.a, contact.b), (t, contact))
        return {"t": path.t[picked].tolist(), "q": path.q[picked].tolist(), "qd": path.qd[picked].tolist(),
                "qdd": path.qdd[picked].tolist(), "tau": torque, "tool_m": [robot.fk(path.q[i])[:3, 3].tolist() for i in picked],
                "duration_s": float(path.t[-1]), "waypoints": [p.tolist() for p in poses], "waypoint_times": list(path.waypoint_times),
                "collisions": [{"a": a, "b": b, "from_s": t} for (a, b), (t, _) in first.items()],
                "assumed_speed": [n for n, v in zip(robot.joint_names, robot.velocity_limits()) if not np.isfinite(v)],
                "units": {"t": "s", "q": "rad or m", "tau": "N m or N"}}

    @app.post("/api/robots/{rid}/simulate")
    def run(rid: str, body: SimulateRequest) -> dict[str, Any]:
        from urdf2dt.dynamics.simulate import simulate

        robot = robot_of(rid)
        try:
            result = simulate(robot, pose(robot, body.q), mode=body.mode, seconds=body.seconds, damping=body.damping,
                              target=None if body.target is None else pose(robot, body.target))
        except np.linalg.LinAlgError as exc:
            raise ValueError("The simulation needs mass and inertia for every moving link. Open the robot with "
                             "estimated masses to try it.") from exc
        keep = np.unique(np.linspace(0, len(result.t) - 1, min(len(result.t), 400)).astype(int))
        return {"t": result.t[keep].tolist(), "q": result.q[keep].tolist(), "qd": result.qd[keep].tolist(),
                "tau": result.tau[keep].tolist(), "kinetic_J": result.kinetic[keep].tolist(), "stopped": result.stopped,
                "tool_m": [robot.fk(result.q[i])[:3, 3].tolist() for i in keep],
                "units": {"t": "s", "q": "rad or m", "tau": "N m or N", "kinetic": "J"}}

    @app.post("/api/robots/{rid}/balance")
    def stand(rid: str, body: CheckRequest) -> dict[str, Any]:
        from urdf2dt.analysis.balance import balance

        robot = robot_of(rid)
        result = balance(robot, pose(robot, body.q))
        return {"mass_kg": result.mass_kg, "centre_m": list(result.centre_m), "support_links": list(result.support_links),
                "support_m": [list(p) for p in result.support_m], "margin_m": result.margin_m, "stands": result.margin_m > 0}

    @app.get("/api/vehicles")
    def vehicles() -> dict[str, Any]:
        from urdf2dt.vehicles import PARAMETERS

        return {"vehicles": {kind: [{"name": n, "label": s[0], "value": s[1], "min": s[2], "max": s[3]}
                                    for n, s in items.items()] for kind, items in PARAMETERS.items()}}

    @app.post("/api/vehicles/run")
    def drive(body: VehicleRequest) -> dict[str, Any]:
        from urdf2dt.vehicles import run_vehicle

        return run_vehicle(body.kind, body.parameters, body.seconds)

    @app.post("/api/robots/{rid}/export")
    def export(rid: str, body: ExportRequest) -> dict[str, Any]:
        robot = robot_of(rid)
        suffix, text = _EXPORTS[body.kind](robot)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "-", robot.name).strip("-") or "robot"
        return {"filename": slug + suffix, "content_base64": base64.b64encode(text.encode("utf-8")).decode("ascii")}


def _mujoco(robot: Robot) -> tuple[str, str]:
    if robot.coupling is not None:
        raise ValueError("the MuJoCo export does not cover linked joints yet; choose a tip before the gripper")
    from urdf2dt.dynamics.mujoco_adapter import mjcf_for

    return "-mujoco.xml", mjcf_for(robot)


def _csv(robot: Robot) -> tuple[str, str]:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["joint", "type", "a_m", "alpha_rad", "d_m", "theta_offset_rad"])
    for name, row in zip(robot.model.joint_names, robot.dh_table()):
        writer.writerow([name, row.joint_type.value, repr(row.a), repr(row.alpha), repr(row.d), repr(row.theta_offset)])
    return "-dh.csv", out.getvalue()


def _links(robot: Robot, prismatic: str, revolute: str) -> str:
    lines = []
    for row in robot.dh_table():
        if row.joint_type == JointType.PRISMATIC:
            lines.append(prismatic.format(theta=repr(row.theta_offset), d=repr(row.d), a=repr(row.a), alpha=repr(row.alpha)))
        else:
            lines.append(revolute.format(theta=repr(row.theta_offset), d=repr(row.d), a=repr(row.a), alpha=repr(row.alpha)))
    return "\n".join(lines)


def _name(robot: Robot) -> str:
    return re.sub(r"[^A-Za-z0-9 _-]", "", robot.name) or "robot"  # goes inside quotes in generated code


def _toolboxes(robot: Robot) -> tuple[str, str]:
    """Base and tool transforms as (MATLAB, Python) matrix text; the DH rows alone leave them out."""
    tool = np.asarray(robot.model.tool_transform, dtype=float)
    base = np.asarray(robot.dh_frames([0.0] * robot.dof)[0], dtype=float)
    return (f"base = {_matlab(base)};\ntool = {_matlab(tool)};", f"base = SE3({base.tolist()!r}, check=False)\n"
            f"tool = SE3({tool.tolist()!r}, check=False)")


def _matlab(matrix: np.ndarray) -> str:
    return "[" + "; ".join(" ".join(repr(float(v)) for v in row) for row in matrix) + "]"


def _matlab_script(robot: Robot) -> tuple[str, str]:
    links = _links(robot, "    Prismatic('theta', {theta}, 'a', {a}, 'alpha', {alpha}, 'offset', {d})",
                   "    Revolute('d', {d}, 'a', {a}, 'alpha', {alpha}, 'offset', {theta})")
    return "_dh.m", ("% Standard DH model from URDF2DT, for Peter Corke's Robotics Toolbox. Metres and radians.\n"
                     f"{_toolboxes(robot)[0]}\nrobot = SerialLink([\n{links}\n], 'name', '{_name(robot)}', 'base', base, 'tool', tool);\n")


def _python_script(robot: Robot) -> tuple[str, str]:
    links = _links(robot, "    PrismaticDH(theta={theta}, a={a}, alpha={alpha}, offset={d}),",
                   "    RevoluteDH(d={d}, a={a}, alpha={alpha}, offset={theta}),")
    return "_dh.py", ("# Standard DH model from URDF2DT, for the Robotics Toolbox for Python. Metres and radians.\n"
                      "from roboticstoolbox import DHRobot, PrismaticDH, RevoluteDH\nfrom spatialmath import SE3\n\n"
                      f"{_toolboxes(robot)[1]}\nrobot = DHRobot([\n{links}\n], name=\"{_name(robot)}\", base=base, tool=tool)\n")


_EXPORTS: dict[str, Callable[[Robot], tuple[str, str]]] = {
    "mujoco": _mujoco, "csv": _csv, "matlab": _matlab_script, "python": _python_script,
    "urdf": lambda robot: (".urdf", robot.tree.source.content.decode("utf-8")),
}
