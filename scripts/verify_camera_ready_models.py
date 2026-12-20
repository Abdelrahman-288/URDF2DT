"""Camera-ready kinematics evidence for the bundled 3R and branched examples.

Run from the repository root with the project interpreter:
    .venv/Scripts/python.exe scripts/verify_camera_ready_models.py
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "urdf2dt-core"))
from urdf2dt.app import Application
from urdf2dt.config import EditorConfig, ValidationConfig
from urdf2dt.dh.global_validation import sample_configurations
from urdf2dt.dh.recompute import FrameEdit
from urdf2dt.kinematics import dh_fk
from urdf2dt.logging_config import git_provenance
from urdf2dt.parser.robot_document import RobotDocument

OUT = ROOT / "outputs/research/paper_camera_ready"
SAMPLES = 200


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rz(angle: float) -> np.ndarray:
    c, s = np.cos(angle), np.sin(angle)
    return np.array([[c, -s, 0.0, 0.0], [s, c, 0.0, 0.0],
                     [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]])


def serial3r_oracle(q: tuple[float, ...]) -> np.ndarray:
    result = np.eye(4)
    result[2, 3] = 0.18
    lengths = (0.35, 0.28, 0.17)
    x = y = angle = 0.0
    for length, coordinate in zip(lengths, q):
        angle += coordinate
        x += length * np.cos(angle)
        y += length * np.sin(angle)
    result[:2, 3] = (x, y)
    result = np.array([[np.cos(angle), -np.sin(angle), 0, x],
                       [np.sin(angle), np.cos(angle), 0, y],
                       [0, 0, 1, 0.18], [0, 0, 0, 1]], dtype=float)
    return result


def branch_oracle(q: tuple[float, ...], side: str) -> np.ndarray:
    yaw = 0.0 if side == "left" else np.pi
    shoulder_y = 0.18 if side == "left" else -0.18
    first, second = yaw + q[0], yaw + q[0] + q[1]
    x = 0.28 * np.cos(first) + 0.22 * np.cos(second)
    y = shoulder_y + 0.28 * np.sin(first) + 0.22 * np.sin(second)
    return np.array([[np.cos(second), -np.sin(second), 0, x],
                     [np.sin(second), np.cos(second), 0, y],
                     [0, 0, 1, 0.40], [0, 0, 0, 1]], dtype=float)


def evaluate(source, source_file: Path, path: tuple[str, ...], oracle, edit_frame: int) -> dict:
    config = EditorConfig(validation=ValidationConfig(samples=SAMPLES, random_seed=42))
    app = Application(source, config)
    for frame in range(1, len(app.run.automatic_model.rows) + 1):
        app.session.unlock_next()
        edit = FrameEdit(0.025, 0.0) if frame == edit_frame else FrameEdit()
        app.session.propose_edit(frame, edit)
        decision = app.session.accept()
        if not decision.valid:
            raise RuntimeError(f"{path[-1]} F{frame} edit rejected: {decision.reason}")
    report = app.validate()
    if not report.passed:
        raise RuntimeError(f"{path[-1]} sampled FK validation failed")
    matrix_error = 0.0
    for q in sample_configurations(app.run.chain, config):
        candidate = np.asarray(dh_fk(app.session.state.working_model, q), dtype=float)
        reference = oracle(q)
        matrix_error = max(matrix_error, float(np.max(np.abs(candidate - reference))))
    return {
        "source_file": source_file.relative_to(ROOT).as_posix(),
        "source_sha256": sha256(source_file),
        "selected_path": list(path),
        "movable_joints": list(app.run.chain.joint_names),
        "joint_types": [row.joint_type.value for row in app.run.automatic_model.rows],
        "samples": SAMPLES,
        "seed": 42,
        "accepted_frame_edit": {"frame": edit_frame, "axial_translation_m": 0.025},
        "fk_report": report.to_dict(),
        "independent_analytic_max_transform_element_error": matrix_error,
    }


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence folder: {OUT}")
    serial_path = ROOT / "robots/curated/serial_arm/serial_arm.urdf"
    branch_path = ROOT / "robots/curated/branched_robot/branched_robot.urdf"
    serial = evaluate(serial_path, serial_path,
                      ("base", "arm_1", "arm_2", "arm_3", "tool"),
                      serial3r_oracle, edit_frame=2)
    document = RobotDocument.load(branch_path)
    branches = []
    for path in document.paths:
        side = "left" if path[-1] == "left_tool" else "right"
        selected = document.select(document.paths.index(path))
        branches.append(evaluate(selected, branch_path, path,
                                 lambda q, side=side: branch_oracle(q, side), edit_frame=2))
    OUT.mkdir(parents=True)
    result = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_provenance": git_provenance(),
        "scope_note": "Kinematic consistency on idealized teaching fixtures; no physical validation.",
        "serial_3r": serial,
        "branched_2r_paths": branches,
    }
    (OUT / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(OUT / "verification.json"),
        "serial_3r_max_analytic_transform_error": serial["independent_analytic_max_transform_element_error"],
        "branched_path_count": len(branches),
        "branched_max_errors": [x["independent_analytic_max_transform_element_error"] for x in branches],
        "samples_per_chain": SAMPLES,
    }, indent=2))


if __name__ == "__main__":
    main()
