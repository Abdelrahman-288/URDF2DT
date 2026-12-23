"""HTTP routes. SI units everywhere: metres, radians, kg, N m, s; every response names its units.

Robots opened through the API live in memory for this process and get an id (``r1``, ``r2``...).
Projects are SQLite files written by the core storage layer (``urdf2dt.storage``).
"""

from __future__ import annotations

import base64
import itertools
import json
import math
import os
import re
import sqlite3
import ssl
import urllib.request
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from urdf2dt import Robot, open_robot, tip_choices
from urdf2dt.api import read_tree
from urdf2dt.edit import Edit
from urdf2dt.parser.repair import repair_urdf
from urdf2dt.parser.xacro_expand import expand_xacro, is_xacro
from urdf2dt.reports import build_content, current_versions, render_html, render_pdf, save_report
from urdf2dt.version import APP_VERSION
from urdf2dt.api import TipChoiceError
from urdf2dt.counts import link_count
from urdf2dt.model.tree import URDFTreeError
from urdf2dt.parser.urdf_input import URDFInput
from urdf2dt.storage.errors import StorageError
from urdf2dt.storage.store import ProjectStore
from urdf2dt_api.display import DEFAULT_PRECISION, MAX_PRECISION, decimal
from urdf2dt.meshes import MAX_TRIANGLES, read_stl, simplify, write_stl
from urdf2dt_api.motion_routes import add_motion_routes
from urdf2dt_api.project_routes import add_project_routes, library
from urdf2dt_api.recent import visible_recent
from urdf2dt.geometry_read import Visual, read_visuals

ROOT = Path(os.environ.get("URDF2DT_ROOT") or Path(__file__).resolve().parents[2])  # the desktop sidecar sets URDF2DT_ROOT
VERSION = APP_VERSION
SAMPLES = {"ur5": {"name": "Industrial arm (UR5)", "path": "robots/ur5/ur5_upstream.urdf"}}
MAX_WORKSPACE_SAMPLES = 100_000
MAX_WORKSPACE_POINTS = 20_000


LATEST = "https://api.github.com/repos/Abdelrahman-288/URDF2DT/releases/latest"
DOWNLOADS = "https://github.com/Abdelrahman-288/URDF2DT/releases/latest"


def _certificates() -> ssl.SSLContext:
    """The system's certificates and certifi's: a packaged Python on macOS or another Linux may find none of its own."""
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        return context
    context.load_verify_locations(certifi.where())
    return context


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class RepairableError(Exception):
    """A rejected URDF that opens once ``repairs`` are made; the screen asks before making them."""

    def __init__(self, cause: URDFTreeError, repairs: list[str]):
        super().__init__(str(cause))
        self.cause, self.repairs = cause, repairs


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EditBody(_Body):
    element: str
    field: str
    value: float


class OpenRequest(_Body):
    sample: str | None = None
    robot_id: str | None = None  # an open robot, to open again with other options
    path: str | None = None
    base: str | None = None
    tip: str | None = None
    repair: bool = False
    estimate_mass: bool = False
    edits: list[EditBody] = Field([], max_length=500)


class Q(_Body):
    q: list[float]


class PrecisionQuery(_Body):
    precision: int = Field(DEFAULT_PRECISION, ge=0, le=MAX_PRECISION)


class IKRequest(_Body):
    target: list[list[float]] = Field(min_length=4, max_length=4)
    seed: list[float] | None = None
    position_only: bool = False
    follow: bool = False  # one quick attempt from the seed, for dragging the tool


class WorkspaceRequest(_Body):
    count: int = Field(10_000, ge=1, le=MAX_WORKSPACE_SAMPLES)
    seed: int = 0
    max_points: int = Field(2_000, ge=1, le=MAX_WORKSPACE_POINTS)


class DynamicsRequest(_Body):
    q: list[float]
    qd: list[float] | None = None
    qdd: list[float] | None = None
    tau: list[float] | None = None


class ProjectSave(_Body):
    robot_id: str
    path: str
    name: str = "project"
    q: list[float] | None = None


class ProjectOpen(_Body):
    path: str
    session_id: int


class ReportRequest(_Body):
    format: str = Field("html", pattern="^(html|pdf)$")
    q: list[float] | None = None
    precision: int = Field(DEFAULT_PRECISION, ge=0, le=MAX_PRECISION)
    angle_unit: str = Field("rad", pattern="^(rad|deg)$")
    project: str = Field(min_length=1, max_length=4096)


class FileCheck(_Body):
    paths: list[str] = Field(max_length=200)


def _num(value: float) -> float | None:
    """JSON has no infinity: unbounded limits become null."""
    return None if not math.isfinite(value) else float(value)


def _matrix(values: Any) -> list[list[float]]:
    return np.asarray(values, dtype=float).tolist()


def _link_names(robot: Robot) -> tuple[str, ...]:
    return (robot.chain.base_link,) + tuple(joint.child_link for joint in robot.chain.joints)


def _open(source: str | Path | URDFInput, body: OpenRequest) -> Robot:
    """The robot with the given tip, or with the best leaf that works."""
    options: dict[str, Any] = {"repair": body.repair, "estimate_mass": body.estimate_mass,
                               "edits": [Edit(e.element, e.field, e.value) for e in body.edits]}
    if body.tip is not None:
        return open_robot(source, base=body.base, tip=body.tip, **options)
    # No tip given: try the leaves best first, so a robot with fingers or sensors opens at its arm's end
    # without a question; the tip can be changed afterwards (tip_choices in the reply).
    choices = tip_choices(read_tree(source, repair=body.repair), body.base)
    first_error: Exception | None = None
    for tip in choices[:8]:
        try:
            return open_robot(source, base=body.base, tip=tip, **options)
        except (ValueError, URDFTreeError) as exc:
            first_error = first_error or exc
    raise first_error or ApiError(422, "invalid_input", "This URDF has no link to use as the tip.")


def _robot_info(rid: str, robot: Robot) -> dict[str, Any]:
    lower, upper = robot.joint_limits
    links = _link_names(robot)
    return {
        "id": rid,
        "name": robot.name,
        "source_path": robot.source_path,
        "base_link": robot.chain.base_link,
        "tip_link": robot.chain.tip_link,
        "tip_choices": tip_choices(robot.tree, robot.chain.base_link),  # best first; the UI lets the user switch
        "dof": robot.dof,
        "joint_names": list(robot.joint_names),
        "joint_types": [kind.value for kind in robot.joint_types],
        "linked_joints": [{"joint": j.name, "follows": j.mimic.joint, "multiplier": j.mimic.multiplier, "offset": j.mimic.offset}
                          for j in robot.tree.joints if j.mimic is not None],
        "mass_estimated": any(w.code == "inertia_estimated" for w in robot.warnings),
        "joint_limits": {"lower": [_num(v) for v in lower], "upper": [_num(v) for v in upper],
                         "units": "rad or m per joint"},
        "link_count": link_count(links),
        "link_count_note": "Base link, every link of the chain to the tip, and links behind fixed joints.",
        "warnings": [{"code": w.code, "message": w.message} for w in robot.warnings],
        "inertia_issues": [{"code": i.code, "message": i.message} for i in robot.inertia_issues()],
    }


def _checked(values: list[float] | None, dof: int, name: str) -> list[float]:
    """A joint vector of the right length; None means all zeros."""
    if values is None:
        return [0.0] * dof
    if len(values) != dof:
        raise ApiError(422, "invalid_length", f"{name} needs {dof} values, got {len(values)}.")
    return [float(v) for v in values]


def create_app(web_dist: Path | None = None) -> FastAPI:
    """The robot engine, and the built screens at / when ``web_dist`` holds an index.html (the desktop window uses this)."""
    app = FastAPI(title="URDF2DT API", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    robots: dict[str, Robot] = {}
    visuals: dict[str, tuple[Visual, ...]] = {}
    ids = itertools.count(1)

    def robot_of(rid: str) -> Robot:
        if rid not in robots:
            raise ApiError(404, "unknown_robot", f"No open robot with id '{rid}'.")
        return robots[rid]

    def register(robot: Robot) -> dict[str, Any]:
        rid = f"r{next(ids)}"
        robots[rid] = robot
        return _robot_info(rid, robot)

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"error": {"code": exc.code, "message": exc.message}})

    def rejected(exc: URDFTreeError, **extra: Any) -> JSONResponse:
        issues = [{"code": i.code, "message": i.message} for i in exc.errors]
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_urdf", "message": "The URDF was rejected.",
                                                                "issues": issues, **extra}})

    @app.exception_handler(URDFTreeError)
    async def _urdf_error(_: Request, exc: URDFTreeError) -> JSONResponse:
        return rejected(exc)

    @app.exception_handler(RepairableError)
    async def _repairable(_: Request, exc: RepairableError) -> JSONResponse:
        return rejected(exc.cause, repairs=exc.repairs)

    @app.exception_handler(ValueError)
    async def _value_error(_: Request, exc: ValueError) -> JSONResponse:
        error: dict[str, Any] = {"code": "invalid_input", "message": str(exc)}
        if isinstance(exc, TipChoiceError):
            error["leaves"] = exc.leaves  # the UI offers these as the tip choice
        return JSONResponse(status_code=422, content={"error": error})

    @app.exception_handler(np.linalg.LinAlgError)
    async def _singular(_: Request, exc: np.linalg.LinAlgError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": {"code": "singular_mass_matrix",
                                                                "message": "The mass matrix is singular at this pose."}})

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": VERSION, "open_robots": len(robots)}

    @app.post("/api/update/check")
    def update() -> dict[str, Any]:
        """The only request that leaves this computer; the screens send it when the person asks or has turned it on."""
        ask = urllib.request.Request(LATEST, headers={"User-Agent": "URDF2DT", "Accept": "application/vnd.github+json"})
        try:
            with urllib.request.urlopen(ask, timeout=8, context=_certificates()) as reply:  # noqa: S310  (a fixed https address)
                latest = str(json.load(reply)["tag_name"]).removeprefix("v")
            newer = _version(latest) > _version(VERSION)
        except (OSError, ValueError, KeyError) as exc:
            raise ApiError(503, "offline", "GitHub could not be reached, so the newest version is not known.") from exc
        return {"current": VERSION, "latest": latest, "newer": newer, "url": DOWNLOADS}

    @app.get("/api/samples")
    def samples() -> dict[str, Any]:
        items = [{"id": key, "name": value["name"], "path": value["path"]} for key, value in SAMPLES.items()]
        return {"samples": items}

    @app.post("/api/robots")
    def open_one(body: OpenRequest) -> dict[str, Any]:
        if [body.sample, body.path, body.robot_id].count(None) != 2:
            raise ApiError(422, "invalid_input", "Give exactly one of sample, path or robot_id.")
        if body.robot_id is not None:
            before = robot_of(body.robot_id)
            again = _open(before.tree.source, body)
            made = tuple(w for w in before.warnings if w.code in ("repaired", "edited"))  # already in the text it is opened from
            return register(replace(again, warnings=made + again.warnings))
        if body.sample is not None:
            if body.sample not in SAMPLES:
                raise ApiError(404, "unknown_sample", f"No sample '{body.sample}'.")
            source: str | Path = ROOT / SAMPLES[body.sample]["path"]
        else:
            source = Path(body.path or "")
            if source.suffix.lower() not in {".urdf", ".xml", ".xacro"}:
                raise ApiError(422, "invalid_input", "Only .urdf, .xacro or .xml files can be opened.")
            if not source.is_file():
                raise ApiError(404, "file_missing", f"File not found: {source}")
        plain: str | Path | URDFInput = expand_xacro(source) if is_xacro(source) else source
        try:
            return register(_open(plain, body))
        except URDFTreeError as exc:
            repairs = [] if body.repair else [i.message.removeprefix("Repaired: ") for i in repair_urdf(plain)[1]]
            if repairs:
                try:
                    _open(plain, body.model_copy(update={"repair": True}))
                except (URDFTreeError, ValueError):
                    raise exc from None  # the repairs would not be enough: do not offer them
                raise RepairableError(exc, repairs) from exc
            raise

    @app.get("/api/robots/{rid}")
    def info(rid: str) -> dict[str, Any]:
        return _robot_info(rid, robot_of(rid))

    @app.get("/api/robots/{rid}/tree")
    def tree(rid: str) -> dict[str, Any]:
        robot = robot_of(rid)
        velocity, effort = dict(robot.tree.velocity_limits), dict(robot.tree.effort_limits)
        joints = [{
            "name": tj.name, "parent": tj.parent, "child": tj.joint.child,
            "type": tj.joint.joint_type.value,
            "velocity": velocity.get(tj.name), "effort": effort.get(tj.name),
            "xyz_m": list(tj.joint.xyz), "rpy_rad": list(tj.joint.rpy), "axis": list(tj.joint.axis),
            "limit": None if tj.joint.limit is None else {"lower": _num(tj.joint.limit.lower),
                                                          "upper": _num(tj.joint.limit.upper)},
            "mimic": tj.mimic is not None,
        } for tj in robot.tree.joints]
        return {"mass_kg": {name: value.mass for name, value in robot.tree.inertials if value is not None},
                "links": list(robot.tree.links), "roots": list(robot.tree.roots), "joints": joints,
                "chain": {"base": robot.chain.base_link, "tip": robot.chain.tip_link,
                          "links": list(_link_names(robot))},
                "units": {"xyz": "m", "rpy": "rad", "limit": "rad or m"}}

    @app.get("/api/robots/{rid}/dh")
    def dh(rid: str, precision: int = DEFAULT_PRECISION) -> dict[str, Any]:
        robot = robot_of(rid)
        p = PrecisionQuery(precision=precision).precision
        rows = []
        for name, row in zip(robot.model.joint_names, robot.dh_table()):
            rows.append({
                "joint": name, "joint_type": row.joint_type.value,
                "a_m": row.a, "alpha_rad": row.alpha, "d_m": row.d, "theta_offset_rad": row.theta_offset,
                "display": {"a": decimal(row.a, p), "alpha": decimal(row.alpha, p),
                            "d": decimal(row.d, p), "theta_offset": decimal(row.theta_offset, p)},
            })
        return {"convention": "standard", "precision": p, "rows": rows,
                "units": {"a": "m", "d": "m", "alpha": "rad", "theta_offset": "rad"}}

    @app.post("/api/robots/{rid}/fk")
    def forward(rid: str, body: Q) -> dict[str, Any]:
        robot = robot_of(rid)
        T = np.asarray(robot.fk(body.q), dtype=float)
        R = T[:3, :3]
        roll = math.atan2(R[2, 1], R[2, 2])
        pitch = math.atan2(-R[2, 0], math.hypot(R[2, 1], R[2, 2]))
        yaw = math.atan2(R[1, 0], R[0, 0])
        return {"matrix": _matrix(T), "position_m": T[:3, 3].tolist(), "rpy_rad": [roll, pitch, yaw],
                "units": {"matrix": "m (translation), unitless rotation", "rpy": "rad"}}

    @app.post("/api/robots/{rid}/jacobian")
    def jacobian(rid: str, body: Q) -> dict[str, Any]:
        robot = robot_of(rid)
        J = robot.jacobian(body.q)
        return {"matrix": _matrix(J), "rows": ["vx", "vy", "vz", "wx", "wy", "wz"],
                "units": {"linear_rows": "m per unit of q", "angular_rows": "rad per unit of q",
                          "unit_of_q": "rad for revolute, m for prismatic"}}

    @app.post("/api/robots/{rid}/ik")
    def inverse(rid: str, body: IKRequest) -> dict[str, Any]:
        from urdf2dt.ik import IKOptions

        robot = robot_of(rid)
        target = np.asarray(body.target, dtype=float)
        if target.shape != (4, 4):
            raise ApiError(422, "invalid_input", "target must be a 4x4 homogeneous matrix.")
        seed = None if body.seed is None else _checked(body.seed, robot.dof, "seed")
        result = robot.ik(target, seed=seed, options=IKOptions(
            position_only=body.position_only, **({"restarts": 1, "max_iterations": 60, "position_tolerance": 1e-6,
                                                  "rotation_tolerance": 1e-6} if body.follow else {})))
        return {"status": result.status, "success": result.success, "reason": result.reason,
                "solutions": [list(s) for s in result.solutions], "distances": list(result.distances),
                "closest": None if result.closest is None else list(result.closest),
                "position_error_m": result.position_error, "rotation_error_rad": result.rotation_error,
                "units": {"solutions": "rad or m per joint", "distances": "rad or m (joint space)"}}

    @app.post("/api/robots/{rid}/manipulability")
    def manipulability(rid: str, body: Q) -> dict[str, Any]:
        m = robot_of(rid).manipulability(body.q)
        return {"yoshikawa": m.yoshikawa, "condition_number": _num(m.condition_number),
                "smallest_singular_value": m.smallest_singular_value, "singular": m.singular,
                "threshold": m.threshold}

    @app.post("/api/robots/{rid}/workspace")
    def workspace(rid: str, body: WorkspaceRequest) -> dict[str, Any]:
        sample = robot_of(rid).sample_workspace(body.count, seed=body.seed)
        n = min(body.max_points, len(sample))
        reach = np.linalg.norm(sample.points, axis=1)
        return {"count": len(sample), "points_m": _matrix(sample.points[:n]),
                "points_returned": n,
                "manipulability_points": [float(v) for v in sample.manipulability[:n]],
                "manipulability": {"min": float(sample.manipulability.min()),
                                   "median": float(np.median(sample.manipulability)),
                                   "max": float(sample.manipulability.max())},
                "singular_fraction": float(np.mean(sample.singular)),
                "reach_m": float(reach.max()), "seed": body.seed,
                "units": {"points": "m, base frame", "reach": "m", "manipulability_points": "w, unitless"}}

    @app.post("/api/robots/{rid}/dynamics")
    def dynamics(rid: str, body: DynamicsRequest) -> dict[str, Any]:
        robot = robot_of(rid)
        q = _checked(body.q, robot.dof, "q")
        qd = _checked(body.qd, robot.dof, "qd")
        out: dict[str, Any] = {
            "mass_matrix": _matrix(robot.mass_matrix(q)),
            "gravity_Nm": robot.gravity(q).tolist(),
            "coriolis_Nm": robot.coriolis(q, qd).tolist(),
            "units": {"mass_matrix": "kg m^2 (kg for prismatic-prismatic)", "gravity": "N m or N",
                      "coriolis": "N m or N", "inverse_dynamics": "N m or N",
                      "forward_dynamics": "rad/s^2 or m/s^2"},
        }
        if body.qdd is not None:
            out["inverse_dynamics_Nm"] = robot.inverse_dynamics(q, qd, _checked(body.qdd, robot.dof, "qdd")).tolist()
        if body.tau is not None:
            try:
                out["forward_dynamics"] = robot.forward_dynamics(q, qd, _checked(body.tau, robot.dof, "tau")).tolist()
            except np.linalg.LinAlgError:
                massless = [i.message.split("'")[1] for i in robot.inertia_issues() if i.code == "inertial_missing"]
                why = (f"these links have no <inertial> in the URDF: {', '.join(massless)}" if massless
                       else "the inertia of some joint's link is zero about its axis at this pose")
                # The other results stay valid, so they are returned with the reason instead of an error.
                out["forward_dynamics_error"] = "Forward dynamics needs mass and inertia for every moving link, but " + why + "."
        return out

    @app.post("/api/robots/{rid}/reports")
    def report(rid: str, body: ReportRequest) -> dict[str, Any]:
        robot = robot_of(rid)
        q = _checked(body.q, robot.dof, "q")
        if not Path(body.project).parent.is_dir():
            raise ApiError(422, "invalid_input", "The folder for the project file does not exist.")
        content = build_content(robot, q, precision=body.precision, angle_unit=body.angle_unit,
                                versions=current_versions())
        generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
        data = (render_html(content, generated).encode("utf-8") if body.format == "html"
                else render_pdf(content, generated))
        try:
            with ProjectStore(body.project) as store:
                report_id = save_report(store, robot, body.format, data)
        except sqlite3.DatabaseError as exc:
            raise ApiError(422, "invalid_project", f"Not a URDF2DT project file: {exc}") from exc
        slug = re.sub(r"[^A-Za-z0-9_-]+", "-", robot.name).strip("-") or "robot"
        return {"report_id": report_id, "project": body.project, "format": body.format,
                "generated_at": generated, "content_sha256": content.digest,
                "filename": f"{slug}-report.{body.format}",
                "content_base64": base64.b64encode(data).decode("ascii"),
                "units": {"q": "rad or m", "angles": body.angle_unit, "precision": body.precision}}

    @app.post("/api/projects/save")
    def save(body: ProjectSave) -> dict[str, Any]:
        robot = robot_of(body.robot_id)
        q = _checked(body.q, robot.dof, "q")
        with library(body.path, create=True) as store:
            rid_db = store.add_robot(body.name)
            model_id = store.add_model(rid_db, "source", robot.tree.source.content)
            session_id = store.add_session(rid_db, model_id, "session", {
                "robot_name": robot.name, "source_path": robot.source_path, "base": robot.chain.base_link,
                "tip": robot.chain.tip_link, "q": q,
                "estimate_mass": any(w.code == "inertia_estimated" for w in robot.warnings)})
        return {"path": body.path, "model_id": model_id, "session_id": session_id,
                "units": {"q": "rad or m"}}

    @app.post("/api/projects/open")
    def open_project(body: ProjectOpen) -> dict[str, Any]:
        if not Path(body.path).is_file():
            raise ApiError(404, "file_missing", f"Project not found: {body.path}")
        with ProjectStore(body.path) as store:
            try:
                session = store.session(body.session_id)
            except StorageError as exc:
                raise ApiError(404, "unknown_session", str(exc)) from exc
            content = store.model_content(session.model_id)
        payload = session.payload
        source = URDFInput(name=f"{payload.get('robot_name') or 'robot'}.urdf", content=content,
                           source_path=payload.get("source_path"))
        # A project imported from the old app names no base or tip, and calls its joint values "pose".
        robot = _open(source, OpenRequest(base=payload.get("base"), tip=payload.get("tip"),
                                          estimate_mass=bool(payload.get("estimate_mass"))))
        info = register(robot)
        pose = payload.get("q", payload.get("pose"))
        if isinstance(pose, list) and len(pose) == robot.dof:
            info["q"] = pose
        return info

    def visuals_of(rid: str) -> tuple[Visual, ...]:
        if rid not in visuals:
            robot = robot_of(rid)
            urdf = None if robot.source_path is None else Path(robot.source_path)
            visuals[rid] = read_visuals(robot.tree.source.content, urdf, robot.tree.links)
        return visuals[rid]

    @app.post("/api/robots/{rid}/frames")
    def frames(rid: str, body: Q) -> dict[str, Any]:
        robot = robot_of(rid)
        on_chain = dict(zip(_link_names(robot), robot.link_frames(_checked(body.q, robot.dof, "q"))))
        return {"links": [{"name": n, "matrix": _matrix(T)} for n, T in on_chain.items()],
                "dh": [{"name": f"F{i}", "matrix": _matrix(T)} for i, T in enumerate(robot.dh_frames(body.q))],
                # Everything off the chain: fingers, other arms, wheels. Drawn, but not part of the DH model.
                "others": [{"name": n, "matrix": _matrix(T)} for n, T in robot.tree_pose().links(body.q).items() if n not in on_chain],
                "units": {"matrix": "m (translation), unitless rotation, base frame"}}

    @app.get("/api/robots/{rid}/visuals")
    def visual_list(rid: str) -> dict[str, Any]:
        items = []
        mesh_index = 0
        for v in visuals_of(rid):
            item: dict[str, Any] = {"link": v.link, "kind": v.kind, "origin_xyz_m": list(v.origin_xyz),
                                    "origin_rpy_rad": list(v.origin_rpy), "size_m": list(v.size), "note": v.note}
            if v.kind == "mesh":
                item["scale"] = list(v.scale)
                item["url"] = f"/api/robots/{rid}/meshes/{mesh_index}"
                item["format"] = (v.mesh_path.suffix.lower() if v.mesh_path else ".stl")[1:]
                mesh_index += 1
            items.append(item)
        return {"visuals": items, "units": {"origin_xyz": "m", "origin_rpy": "rad", "size": "m"}}

    @app.get("/api/robots/{rid}/meshes/{index}")
    def mesh(rid: str, index: int) -> Response:
        meshes = [v for v in visuals_of(rid) if v.kind == "mesh"]
        if not 0 <= index < len(meshes):
            raise ApiError(404, "unknown_mesh", f"No mesh {index} for this robot.")
        path = meshes[index].mesh_path
        if path is None:
            raise ApiError(404, "unknown_mesh", "The mesh file is missing.")
        if path.suffix.lower() != ".stl":
            # OBJ and COLLADA are parsed and simplified in the browser (three.js loaders); the bytes go as they are.
            media = "model/vnd.collada+xml" if path.suffix.lower() == ".dae" else "text/plain"
            return Response(content=path.read_bytes(), media_type=media, headers={"X-Simplified": "false"})
        triangles = read_stl(path.read_bytes())
        simplified = simplify(triangles, MAX_TRIANGLES)
        return Response(content=write_stl(simplified), media_type="model/stl",
                        headers={"X-Triangles": str(len(simplified)),
                                 "X-Simplified": str(len(simplified) < len(triangles)).lower()})

    @app.post("/api/files/check")
    def check(body: FileCheck) -> dict[str, Any]:
        present = visible_recent({"path": p} for p in body.paths)
        existing = [r["path"] for r in present]
        return {"existing": existing, "missing": [p for p in body.paths if p not in existing]}

    add_motion_routes(app, robot_of)
    add_project_routes(app)

    if web_dist is not None and (web_dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")

        @app.middleware("http")
        async def _fresh_page(request: Request, call_next: Any) -> Any:
            # index.html names the hashed bundles, so it must never come from a cache after an update.
            response = await call_next(request)
            if not request.url.path.startswith(("/api/", "/assets/")):
                response.headers["Cache-Control"] = "no-cache"
            return response
    return app
