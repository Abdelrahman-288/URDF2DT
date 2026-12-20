"""Reference snapshots of the current Standard-DH kernel (phase 0).

Each snapshot stores the DH rows, base and tool transforms, DH frames, DH and
URDF forward kinematics, and geometric Jacobians at fixed joint configurations.
The tests in tests/test_reference_snapshots.py recompute these values and compare
them with tolerance ABS_TOL. Regenerate only when a change in a number is approved:

    python -m tests.reference.generate_snapshots
"""

from __future__ import annotations

import dataclasses
import json
import math
import sys
from enum import Enum
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"
ABS_TOL = 1e-12

# Robot name -> URDF path under the repository root. The Panda entry is a serial-only
# derived file (robots/panda/panda_serial.urdf); the original Panda URDFs are rejected by the v1 parser.
ROBOTS = {
    "ur5": "robots/ur5/ur5_serial.urdf",
    "scara": "robots/scara/scara_rrpr.urdf",
    "panda": "robots/panda/panda_serial.urdf",
}
SEEDS = (1, 2, 3)


def plain(value):
    """Convert kernel values to JSON-ready data without losing float precision."""
    if isinstance(value, Enum):
        return value.name
    if dataclasses.is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, (tuple, list)):
        return [plain(item) for item in value]
    return value


def configurations(count: int) -> list[list[float]]:
    """Zero pose plus three deterministic poses; no random numbers, so results are reproducible."""
    poses = [[0.0] * count]
    for seed in SEEDS:
        poses.append([0.3 * math.sin(0.7 * (k + 1) * seed) for k in range(count)])
    return poses


def snapshot(relative_path: str) -> dict:
    from urdf2dt.jacobian import geometric_jacobian
    from urdf2dt.kinematics import dh_frame_transforms, dh_fk, urdf_fk
    from urdf2dt.pipeline import generate_automatic_model

    result = generate_automatic_model(ROOT / relative_path)
    model = result.automatic_model
    queries = configurations(len(model.rows))
    return {
        "source": relative_path,
        "robot": model.robot_name,
        "rows": plain(model.rows),
        "base_transform": plain(model.base_transform),
        "tool_transform": plain(model.tool_transform),
        "configurations": queries,
        "dh_frames": [plain(dh_frame_transforms(model, q)) for q in queries],
        "dh_fk": [plain(dh_fk(model, q)) for q in queries],
        "urdf_fk": [plain(urdf_fk(result.chain, q)) for q in queries],
        "jacobian": [plain(geometric_jacobian(model, q)) for q in queries],
    }


def main() -> None:
    sys.path.insert(0, str(ROOT))
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    for name, path in ROBOTS.items():
        data = snapshot(path)
        target = SNAPSHOT_DIR / f"{name}.json"
        target.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {target}")


if __name__ == "__main__":
    main()
