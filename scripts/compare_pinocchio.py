"""Compare URDF2DT with Pinocchio on every robot under robots/, and write the result as a Markdown page.

    python scripts/compare_pinocchio.py docs/pinocchio_comparison.md

Needs ``pin`` (Linux or macOS; the CI job "Pinocchio" runs this). For each robot, at five random poses inside the
limits: tool pose, Jacobian, gravity torques and mass matrix. URDF2DT computes the chain from base to tool, so
Pinocchio gets the same file cut down to that chain. Joints that follow another (mimic) are compared after both
sides are reduced to the free joints.
"""

from __future__ import annotations

import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "urdf2dt-core")]

from defusedxml import ElementTree  # noqa: E402

import urdf2dt  # noqa: E402

POSES = 5
LIMIT = 1e-6  # above this (relative to the largest entry, or absolute below 1) a robot is reported as different


def chain_only(robot) -> str:
    """The robot's file with only the links and joints of the chain, and without mimic tags."""
    links = {robot.chain.base_link, *(j.child_link for j in robot.chain.joints)}
    joints = {j.name for j in robot.chain.joints}
    root = ElementTree.fromstring(robot.tree.source.content)
    for element in list(root):
        keep = (element.tag == "link" and element.get("name") in links) or (element.tag == "joint" and element.get("name") in joints)
        if not keep:
            root.remove(element)
            continue
        for part in [e for e in element if e.tag in ("mimic", "visual", "collision")]:
            element.remove(part)
    return ElementTree.tostring(root, encoding="unicode")


def difference(ours, theirs) -> float:
    return float(np.max(np.abs(ours - theirs)) / max(1.0, np.max(np.abs(theirs))))


def compare(path: Path) -> dict:
    import pinocchio as pin

    row: dict = {"file": path.relative_to(ROOT / "robots").as_posix()}
    robot = None
    for repair in (False, True):
        try:
            for tip in urdf2dt.tip_choices(urdf2dt.read_tree(path, repair=repair))[:8]:
                try:
                    robot = urdf2dt.open_robot(path, tip=tip, repair=repair)
                    break
                except ValueError:
                    continue
        except ValueError:
            continue
        if robot is not None:
            break
    if robot is None:
        return row | {"state": "not opened"}
    try:
        model = pin.buildModelFromXML(chain_only(robot))
    except Exception as exc:  # noqa: BLE001
        return row | {"state": "Pinocchio refused the file", "note": str(exc).strip().splitlines()[0][:120]}
    data = model.createData()
    names = [r.joint_name for r in robot.model.rows]
    joints = [model.joints[model.getJointId(n)] for n in names]
    zero = np.zeros(robot.dof)
    offset = np.array(robot.row_values(zero), dtype=float)
    spread = np.array([np.array(robot.row_values(e), dtype=float) - offset for e in np.eye(robot.dof)]).T  # rows x free joints
    lower, upper = robot.joint_limits
    low, high = np.where(np.isfinite(lower), lower, -np.pi), np.where(np.isfinite(upper), upper, np.pi)
    frame = model.getFrameId(robot.chain.tip_link, pin.FrameType.BODY)
    world = pin.ReferenceFrame.LOCAL_WORLD_ALIGNED
    worst: dict[str, float] = {}
    has_mass = True
    for q in np.random.default_rng(0).uniform(low, high, size=(POSES, robot.dof)):
        full = np.array(robot.row_values(q), dtype=float)
        configuration = pin.neutral(model)
        to_free = np.zeros((model.nv, robot.dof))
        for joint, value, share in zip(joints, full, spread):
            configuration[joint.idx_q:joint.idx_q + joint.nq] = [value] if joint.nq == 1 else [np.cos(value), np.sin(value)]
            to_free[joint.idx_v] = share
        pin.forwardKinematics(model, data, configuration)
        pin.updateFramePlacements(model, data)
        found = {
            "pose": difference(robot.fk_urdf(q), data.oMf[frame].homogeneous),
            "jacobian": difference(robot.jacobian(q), np.reshape(pin.computeFrameJacobian(model, data, configuration, frame, world), (6, model.nv)) @ to_free),
        }
        if has_mass:
            try:
                gravity, mass = robot.gravity(q), robot.mass_matrix(q)
            except (ValueError, np.linalg.LinAlgError):
                has_mass = False
            has_mass = has_mass and bool(mass.any())
            if has_mass:
                theirs = np.triu(np.reshape(pin.crba(model, data, configuration), (model.nv, model.nv)))
                theirs = theirs + np.triu(theirs, 1).T
                found["gravity"] = difference(gravity, to_free.T @ pin.computeGeneralizedGravity(model, data, configuration))
                found["mass matrix"] = difference(mass, to_free.T @ theirs @ to_free)
        for key, value in found.items():
            worst[key] = max(worst.get(key, 0.0), value)
    state = "same" if max(worst.values()) < LIMIT else "different"
    return row | {"state": state, "dof": robot.dof, "tip": robot.chain.tip_link, "worst": worst}


def safe(path: Path) -> dict:
    try:
        return compare(path)
    except Exception as exc:  # noqa: BLE001
        return {"file": path.relative_to(ROOT / "robots").as_posix(), "state": "error", "note": f"{type(exc).__name__}: {str(exc)[:150]}"}


def page(rows: list[dict], version: str) -> str:
    count = Counter(r["state"] for r in rows)
    keys = ("pose", "jacobian", "gravity", "mass matrix")
    compared = [r for r in rows if "worst" in r]
    lines = [
        "# URDF2DT compared with Pinocchio", "",
        f"Written by `scripts/compare_pinocchio.py` with Pinocchio {version}: {len(rows)} robot files, {POSES} random poses each.", "",
        f"- Same result: **{count['same']} of {len(compared)}** robots that both programs opened (largest difference below {LIMIT:g}).",
        *(f"- {state}: {number}" for state, number in sorted(count.items()) if state != "same"), "",
        "Differences are relative to the largest entry, or absolute when that is below 1. `—` means the file has no usable mass data.", "",
        "| Quantity | Robots compared | Largest difference |", "|---|---:|---:|",
        *(f"| {k} | {sum(k in r['worst'] for r in compared)} | {max((r['worst'][k] for r in compared if k in r['worst']), default=0):.1e} |" for k in keys),
        "", "| Robot file | Free joints | Tool pose | Jacobian | Gravity | Mass matrix |", "|---|---:|---:|---:|---:|---:|",
        *(f"| {r['file']} | {r['dof']} | " + " | ".join(f"{r['worst'][k]:.0e}" if k in r["worst"] else "—" for k in keys)
          + (" |" if r["state"] == "same" else " **different** |") for r in compared),
        "", "## Not compared", "", "| Robot file | Why |", "|---|---|",
        *(f"| {r['file']} | {r['state']}{': ' + r['note'].replace('|', '/') if r.get('note') else ''} |" for r in rows if "worst" not in r), ""]
    return "\n".join(lines)


def main() -> int:
    import pinocchio as pin

    files = sorted((ROOT / "robots").rglob("*.urdf"))
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(safe, files, chunksize=4))
    text = page(rows, pin.__version__)
    Path(sys.argv[1]).write_text(text, encoding="utf-8", newline="\n")
    print(text.split("| Robot file")[0])
    for row in rows:
        if row["state"] in ("different", "error"):
            print(row)
    return 1 if any(r["state"] == "error" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
