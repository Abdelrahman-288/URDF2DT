"""Independently compare Panda URDF and Standard-DH forward kinematics.

This script parses the raw URDF, implements joint-origin/motion FK directly,
and separately evaluates the Standard-DH product. It checks the Panda arm-only
path and both 7R+1P finger paths with deterministic seeded samples.

Run from the repository root:
    .venv/Scripts/python.exe scripts/verify_panda_independent_fk.py
"""
from __future__ import annotations

import hashlib
import json
from math import acos, cos, pi, sin, sqrt
from pathlib import Path
import random
import sys
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "urdf2dt-core"))
URDF = ROOT / "robots/franka_panda/panda.urdf"
OUTPUT = ROOT / "outputs/research/paper_camera_ready/panda_independent_fk.json"
SAMPLES = 50
SEED = 42
POSITION_TOLERANCE_M = 1e-4
ORIENTATION_TOLERANCE_RAD = 1e-4


def rpy_matrix(rpy: np.ndarray) -> np.ndarray:
    roll, pitch, yaw = rpy
    cr, sr, cp, sp, cy, sy = cos(roll), sin(roll), cos(pitch), sin(pitch), cos(yaw), sin(yaw)
    return np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ], dtype=float)


def origin_transform(joint: ET.Element) -> np.ndarray:
    origin = joint.find("origin")
    xyz = np.fromstring(origin.get("xyz", "0 0 0"), sep=" ") if origin is not None else np.zeros(3)
    rpy = np.fromstring(origin.get("rpy", "0 0 0"), sep=" ") if origin is not None else np.zeros(3)
    result = np.eye(4)
    result[:3, :3] = rpy_matrix(rpy)
    result[:3, 3] = xyz
    return result


def motion_transform(joint: ET.Element, q: float) -> np.ndarray:
    result = np.eye(4)
    kind = joint.get("type")
    if kind == "fixed":
        return result
    axis_element = joint.find("axis")
    axis = np.fromstring(axis_element.get("xyz", "1 0 0"), sep=" ") if axis_element is not None else np.array([1., 0., 0.])
    axis = axis / np.linalg.norm(axis)
    if kind == "prismatic":
        result[:3, 3] = axis * q
        return result
    if kind not in {"revolute", "continuous"}:
        raise ValueError(f"Unsupported joint type in selected path: {kind}")
    x, y, z = axis
    c, s = cos(q), sin(q)
    one_c = 1 - c
    result[:3, :3] = np.array([
        [c + x*x*one_c, x*y*one_c - z*s, x*z*one_c + y*s],
        [y*x*one_c + z*s, c + y*y*one_c, y*z*one_c - x*s],
        [z*x*one_c - y*s, z*y*one_c + x*s, c + z*z*one_c],
    ])
    return result


def raw_path_joints(root: ET.Element, path: tuple[str, ...]) -> list[ET.Element]:
    child_joint = {joint.find("child").get("link"): joint for joint in root.findall("joint")}
    return [child_joint[child] for child in path[1:]]


def sample_values(joints: list[ET.Element], sample_count: int = SAMPLES,
                  seed: int = SEED) -> tuple[tuple[float, ...], ...]:
    active = [j for j in joints if j.get("type") != "fixed"]
    rng = random.Random(seed)
    values = [(0.0,) * len(active)]
    for _ in range(sample_count - 1):
        sample = []
        for joint in active:
            kind = joint.get("type")
            limit = joint.find("limit")
            if kind == "continuous" or limit is None:
                lower, upper = -pi, pi
            else:
                lower = float(limit.get("lower", -pi))
                upper = float(limit.get("upper", pi))
            sample.append(rng.uniform(lower, upper))
        values.append(tuple(sample))
    return tuple(values)


def urdf_fk(joints: list[ET.Element], q: tuple[float, ...]) -> np.ndarray:
    result = np.eye(4)
    active = iter(q)
    for joint in joints:
        result = result @ origin_transform(joint)
        if joint.get("type") == "fixed":
            continue
        result = result @ motion_transform(joint, next(active))
    return result


def standard_dh(a: float, alpha: float, d: float, theta: float) -> np.ndarray:
    ct, st, ca, sa = cos(theta), sin(theta), cos(alpha), sin(alpha)
    return np.array([
        [ct, -st * ca, st * sa, a * ct],
        [st, ct * ca, -ct * sa, a * st],
        [0., sa, ca, d],
        [0., 0., 0., 1.],
    ])


def dh_fk(model, q: tuple[float, ...]) -> np.ndarray:
    result = np.array(model.base_transform, dtype=float)
    for row, coordinate in zip(model.rows, q, strict=True):
        displacement = row.joint_sign * coordinate
        if row.joint_type.value == "prismatic":
            d, theta = row.d + displacement, row.theta_offset
        else:
            d, theta = row.d, row.theta_offset + displacement
        result = result @ standard_dh(row.a, row.alpha, d, theta)
    return result @ np.array(model.tool_transform, dtype=float)


def orientation_error(reference: np.ndarray, candidate: np.ndarray) -> float:
    trace = float(np.trace(reference[:3, :3].T @ candidate[:3, :3]))
    return acos(max(-1.0, min(1.0, (trace - 1.0) / 2.0)))


def check_path(root: ET.Element, path: tuple[str, ...]) -> dict:
    from urdf2dt.app import Application
    from urdf2dt.config import EditorConfig
    from urdf2dt.parser.robot_document import RobotDocument

    document = RobotDocument.load(URDF)
    path_index = document.paths.index(path)
    app = Application(document.select(path_index), EditorConfig())
    joints = raw_path_joints(root, path)
    configurations = sample_values(joints)
    if len(app.run.automatic_model.rows) != len(configurations[0]):
        raise RuntimeError(f"Independent joint count does not match DH rows for {path[-1]}")
    position_errors, orientation_errors, matrix_errors = [], [], []
    for q in configurations:
        reference = urdf_fk(joints, q)
        candidate = dh_fk(app.run.automatic_model, q)
        position_errors.append(float(np.linalg.norm(reference[:3, 3] - candidate[:3, 3])))
        orientation_errors.append(orientation_error(reference, candidate))
        matrix_errors.append(float(np.max(np.abs(reference - candidate))))
    joint_types = [j.get("type") for j in joints if j.get("type") != "fixed"]
    summary = {
        "selected_path": list(path),
        "movable_joint_count": len(joint_types),
        "joint_types": joint_types,
        "sample_count": SAMPLES,
        "seed": SEED,
        "zero_pose_included": True,
        "position_tolerance_m": POSITION_TOLERANCE_M,
        "orientation_tolerance_rad": ORIENTATION_TOLERANCE_RAD,
        "max_position_error_m": max(position_errors),
        "max_orientation_error_rad": max(orientation_errors),
        "max_transform_element_error": max(matrix_errors),
        "passed": max(position_errors) <= POSITION_TOLERANCE_M and max(orientation_errors) <= ORIENTATION_TOLERANCE_RAD,
    }
    return summary


def main() -> None:
    if OUTPUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUTPUT}")
    from urdf2dt.parser.robot_document import RobotDocument

    document = RobotDocument.load(URDF)
    root = ET.fromstring(URDF.read_bytes())
    selected = [path for path in document.paths if path[-1] in {"panda_leftfinger", "end_effector_frame"}]
    if len(selected) != 2:
        raise RuntimeError(f"Expected Panda arm and left-finger paths, found {[p[-1] for p in selected]}")
    results = [check_path(root, path) for path in selected]
    output = {
        "method": "Independent direct URDF XML FK versus separately implemented Standard-DH product; no application FK evaluator reused.",
        "source_file": URDF.relative_to(ROOT).as_posix(),
        "source_sha256": hashlib.sha256(URDF.read_bytes()).hexdigest(),
        "upstream": "https://github.com/ankurhanda/robot-assets/tree/12f1a3c89c9975194551afaed0dfae1e09fdb27c/urdfs/robots/franka_panda",
        "paths": results,
    }
    if not all(result["passed"] for result in results):
        raise RuntimeError(json.dumps(results, indent=2))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "paths": results}, indent=2))


if __name__ == "__main__":
    main()
