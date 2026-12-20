"""CAD-export origin perturbation and descriptive runtime evidence.

Run from the repository root:
    .venv/Scripts/python.exe scripts/verify_cad_noise_and_runtime.py

The QArm source URDF identifies SolidWorks URDF Exporter 1.5.1. A separate,
deterministic synthetic variant perturbs each active joint origin by bounded
translation and RPY offsets. This is a sensitivity test, not measured exporter
noise or a claim about physical QArm accuracy.
"""
from __future__ import annotations

import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "urdf2dt-core"))
from urdf2dt.app import Application
from urdf2dt.config import EditorConfig, ValidationConfig
from urdf2dt.dh.recompute import FrameEdit
from urdf2dt.dh.global_validation import validate_global_fk
from urdf2dt.parser.robot_document import RobotDocument
from urdf2dt.parser.urdf_input import URDFInput

from verify_panda_independent_fk import (
    dh_fk as independent_dh_fk,
    motion_transform,
    orientation_error,
    origin_transform,
    raw_path_joints,
    sample_values,
    urdf_fk as independent_urdf_fk,
)

QARM_PATH = ROOT / "robots/qarm_description/urdf/quanserQArm.urdf"
OUT = ROOT / "outputs/research/paper_camera_ready/cad_noise_runtime.json"
SEED = 42
NOISE_SAMPLES = 200
BENCHMARK_SAMPLES = 50
BENCHMARK_REPEATS = 3
TRANSLATION_NOISE_M = 0.0005
ROTATION_NOISE_DEG = 0.01
TRANS_SIGNS = ((1, -1, 1), (-1, 1, -1), (1, 1, -1), (-1, -1, 1))
ROT_SIGNS = ((1, -1, 1), (-1, 1, -1), (1, 1, -1), (-1, -1, 1))


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def selected_input(path: Path, target: str | None = None) -> tuple[URDFInput, tuple[str, ...]]:
    document = RobotDocument.load(path)
    candidates = [(i, chain) for i, chain in enumerate(document.paths)
                  if target is None or chain[-1] == target]
    if len(candidates) != 1:
        raise ValueError(f"Expected one path ending at {target!r} in {path}; got {candidates}")
    index, chain = candidates[0]
    return document.select(index), chain


def make_synthetic_perturbation(source: URDFInput) -> tuple[URDFInput, dict]:
    root = ET.fromstring(source.content)
    active = [joint for joint in root.findall("joint") if joint.get("type") in {"revolute", "continuous", "prismatic"}]
    if len(active) != 4:
        raise ValueError(f"Expected four active QArm joints, found {len(active)}")
    details = []
    angle = np.deg2rad(ROTATION_NOISE_DEG)
    for index, joint in enumerate(active):
        origin = joint.find("origin")
        if origin is None:
            origin = ET.SubElement(joint, "origin")
        xyz = np.fromstring(origin.get("xyz", "0 0 0"), sep=" ")
        rpy = np.fromstring(origin.get("rpy", "0 0 0"), sep=" ")
        translation_delta = np.asarray(TRANS_SIGNS[index], dtype=float) * TRANSLATION_NOISE_M
        rotation_delta = np.asarray(ROT_SIGNS[index], dtype=float) * angle
        origin.set("xyz", " ".join(f"{v:.17g}" for v in xyz + translation_delta))
        origin.set("rpy", " ".join(f"{v:.17g}" for v in rpy + rotation_delta))
        details.append({
            "joint": joint.get("name"),
            "translation_delta_parent_frame_m": translation_delta.tolist(),
            "rpy_delta_rad": rotation_delta.tolist(),
        })
    content = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    noisy = URDFInput("quanserQArm_synthetic_origin_noise.urdf", content, source.source_path)
    return noisy, {
        "type": "synthetic deterministic bounded origin perturbation",
        "maximum_absolute_translation_component_m": TRANSLATION_NOISE_M,
        "maximum_absolute_rpy_component_rad": float(angle),
        "joint_origin_deltas": details,
        "physical_noise_claim": False,
    }


def accept_unchanged_frames(app: Application) -> None:
    for frame in range(1, len(app.run.automatic_model.rows) + 1):
        app.session.unlock_next()
        app.session.propose_edit(frame, FrameEdit(0.0, 0.0))
        result = app.session.accept()
        if not result.valid:
            raise RuntimeError(f"Could not confirm F{frame}: {result.reason}")


def evaluate_qarm_input(source: URDFInput, path: tuple[str, ...]) -> dict:
    root = ET.fromstring(source.content)
    joints = raw_path_joints(root, path)
    config = EditorConfig(validation=ValidationConfig(samples=NOISE_SAMPLES, random_seed=SEED))
    app = Application(source, config)
    accept_unchanged_frames(app)
    report = app.validate()
    if not report.passed:
        raise RuntimeError(f"URDF2DT sampled FK validation failed for {source.name}")
    configurations = sample_values(joints, NOISE_SAMPLES, SEED)
    position_errors, orientation_errors, matrix_errors = [], [], []
    baseline_poses = []
    for q in configurations:
        reference = independent_urdf_fk(joints, q)
        candidate = independent_dh_fk(app.run.automatic_model, q)
        baseline_poses.append(reference)
        position_errors.append(float(np.linalg.norm(reference[:3, 3] - candidate[:3, 3])))
        orientation_errors.append(orientation_error(reference, candidate))
        matrix_errors.append(float(np.max(np.abs(reference - candidate))))
    return {
        "source_sha256": source.sha256,
        "selected_path": list(path),
        "joint_names": list(app.run.chain.joint_names),
        "joint_types": [row.joint_type.value for row in app.run.automatic_model.rows],
        "sample_count": NOISE_SAMPLES,
        "seed": SEED,
        "application_fk_validation": report.to_dict()["summary"],
        "independent_direct_urdf_vs_dh": {
            "max_position_error_m": max(position_errors),
            "max_orientation_error_rad": max(orientation_errors),
            "max_transform_element_error": max(matrix_errors),
        },
        "reference_poses": baseline_poses,
        "app": app,
        "joints": joints,
        "configurations": configurations,
    }


def benchmark(source: URDFInput, selected_path: tuple[str, ...], samples: int = BENCHMARK_SAMPLES) -> dict:
    config = EditorConfig(validation=ValidationConfig(samples=samples, random_seed=SEED))
    generation_times = []
    app = None
    for _ in range(BENCHMARK_REPEATS + 1):
        start = time.perf_counter_ns()
        current = Application(source, config)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if app is not None:
            generation_times.append(elapsed)
        app = current
    assert app is not None
    warm = validate_global_fk(app.run.chain, app.run.automatic_model, config)
    if not warm.passed:
        raise RuntimeError(f"Benchmark validation failed for {source.name}")
    validation_times = []
    for _ in range(BENCHMARK_REPEATS):
        start = time.perf_counter_ns()
        report = validate_global_fk(app.run.chain, app.run.automatic_model, config)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        if not report.passed:
            raise RuntimeError(f"Benchmark validation failed for {source.name}")
        validation_times.append(elapsed)
    return {
        "selected_path": list(selected_path),
        "joint_count": len(app.run.automatic_model.rows),
        "joint_types": [row.joint_type.value for row in app.run.automatic_model.rows],
        "sample_count": samples,
        "seed": SEED,
        "repetitions_after_one_warmup": BENCHMARK_REPEATS,
        "median_model_generation_ms": statistics.median(generation_times),
        "median_global_fk_validation_ms": statistics.median(validation_times[1:]),
    }


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"Refusing to overwrite existing evidence: {OUT}")
    qarm_input, qarm_chain = selected_input(QARM_PATH, "END-EFFECTOR")
    noisy_input, perturbation = make_synthetic_perturbation(qarm_input)
    clean = evaluate_qarm_input(qarm_input, qarm_chain)
    noisy = evaluate_qarm_input(noisy_input, qarm_chain)
    clean_changes, angle_changes = [], []
    for q, clean_pose in zip(clean["configurations"], clean["reference_poses"], strict=True):
        noisy_pose = independent_urdf_fk(noisy["joints"], q)
        clean_changes.append(float(np.linalg.norm(clean_pose[:3, 3] - noisy_pose[:3, 3])))
        angle_changes.append(orientation_error(clean_pose, noisy_pose))
    perturbation_effect = {
        "max_position_change_m": max(clean_changes),
        "rms_position_change_m": float(np.sqrt(np.mean(np.square(clean_changes)))),
        "max_orientation_change_rad": max(angle_changes),
        "rms_orientation_change_rad": float(np.sqrt(np.mean(np.square(angle_changes)))),
    }

    benchmark_specs = [
        ("QArm original SolidWorks-exported 4R", qarm_input, qarm_chain),
        ("QArm synthetic perturbed-origin 4R", noisy_input, qarm_chain),
    ]
    extras = [
        (ROOT / "robots/ur5/ur5_serial.urdf", "tool0", "UR5 6R"),
        (ROOT / "robots/franka_panda/panda.urdf", "end_effector_frame", "Panda arm 7R"),
        (ROOT / "robots/franka_panda/panda.urdf", "panda_leftfinger", "Panda finger path 7R+1P"),
        (ROOT / "robots/scara/scara_rrpr.urdf", "tool", "SCARA RRPR"),
    ]
    for path, target, label in extras:
        source, chain = selected_input(path, target)
        benchmark_specs.append((label, source, chain))
    runtimes = [{"model": name, **benchmark(source, path)} for name, source, path in benchmark_specs]

    try:
        import casadi
        casadi_version = casadi.__version__
    except Exception:
        casadi_version = "unknown"
    report = {
        "qarm_origin_experiment": {
            "source_file": QARM_PATH.relative_to(ROOT).as_posix(),
            "source_sha256": sha256(QARM_PATH.read_bytes()),
            "source_provenance": "URDF header states SolidWorks to URDF Exporter 1.5.1; metadata points to the MathWorks Robot Library Data File Exchange.",
            "upstream_url": "https://www.mathworks.com/matlabcentral/fileexchange/98714-robotics-system-toolbox-robot-library-data",
            "perturbation": perturbation,
            "clean_model": {k: v for k, v in clean.items() if k not in {"reference_poses", "app", "joints", "configurations"}},
            "synthetic_perturbed_model": {k: v for k, v in noisy.items() if k not in {"reference_poses", "app", "joints", "configurations"}},
            "perturbation_effect_on_model_fk": perturbation_effect,
            "interpretation": "The direct URDF-to-DH residual measures conversion consistency for each exact input. The clean-to-perturbed pose difference measures the effect of the imposed origin changes; neither establishes physical accuracy or the magnitude of real exporter noise.",
        },
        "runtime_benchmark": {
        "method": "Median wall time; Application construction measures parsing and automatic DH generation. Global FK validation measures one complete validate_global_fk pass, including CasADi setup and sampled evaluation, on the automatic model.",
            "samples_per_validation": BENCHMARK_SAMPLES,
            "seed": SEED,
            "warmup": "One construction warmup and one validation warmup per case, excluded from reported medians.",
            "repeats": BENCHMARK_REPEATS,
            "hardware_software": {
                "platform": platform.platform(),
                "processor": platform.processor(),
                "logical_cpu_count": __import__("os").cpu_count(),
                "python": platform.python_version(),
                "numpy": np.__version__,
                "casadi": casadi_version,
            },
            "results": runtimes,
            "scope_note": "Descriptive timings from one local machine; no cross-framework or hardware baseline is claimed.",
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, default=lambda x: float(x) if isinstance(x, np.floating) else x) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(OUT),
        "qarm_clean_independent": report["qarm_origin_experiment"]["clean_model"]["independent_direct_urdf_vs_dh"],
        "qarm_noisy_independent": report["qarm_origin_experiment"]["synthetic_perturbed_model"]["independent_direct_urdf_vs_dh"],
        "qarm_perturbation_effect": perturbation_effect,
        "runtime_ms": runtimes,
    }, indent=2))


if __name__ == "__main__":
    main()
