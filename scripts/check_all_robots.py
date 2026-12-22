"""Open every URDF under robots/ and run each feature on it; print one line per robot and a summary.

    python scripts/check_all_robots.py [--json out.json]

The tip is chosen the way the app chooses it when the user does not (urdf2dt.tip_choices).
Forward dynamics is left out: it needs <inertial> data that many files do not have (the app says so).
Each feature is run in isolation, so one failure does not hide the others.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")]

import urdf2dt  # noqa: E402
from urdf2dt.parser.urdf_tree import load_tree  # noqa: E402


def features(robot) -> dict:
    lower, upper = robot.joint_limits
    lo = np.where(np.isfinite(lower), lower, -np.pi)
    hi = np.where(np.isfinite(upper), upper, np.pi)
    rng = np.random.default_rng(1)
    q = lo + (hi - lo) * rng.uniform(0.3, 0.7, size=len(lo))
    checks = {
        "fk": lambda: robot.fk(q),
        "fk_matches_urdf": lambda: _close(robot.fk(q), robot.fk_urdf(q)),
        "jacobian": lambda: robot.jacobian(q),
        "ik": lambda: _ik(robot, q),
        "manipulability": lambda: robot.manipulability(q),
        "workspace": lambda: robot.sample_workspace(2000),
        "dynamics": lambda: (robot.mass_matrix(q), robot.gravity(q)),
        "visuals": lambda: _visuals(robot),
    }
    out = {}
    for name, run in checks.items():
        try:
            run()
            out[name] = "ok"
        except Exception as exc:  # noqa: BLE001  (report every feature)
            out[name] = f"{type(exc).__name__}: {str(exc)[:160]}"
    return out


def _close(a, b) -> None:
    if not np.allclose(a, b, atol=1e-9):
        raise AssertionError(f"DH and URDF FK differ by {np.max(np.abs(np.asarray(a) - np.asarray(b))):.3g}")


def _ik(robot, q) -> None:
    result = robot.ik(robot.fk(q), seed=q)
    if not result.success:
        raise AssertionError(result.reason)


def _visuals(robot) -> None:
    from urdf2dt.geometry_read import read_visuals  # noqa: PLC0415

    links = (robot.chain.base_link, *[j.child_link for j in robot.chain.joints])
    read_visuals(robot.tree.source.content, None if robot.source_path is None else Path(robot.source_path), links)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", type=Path)
    parser.add_argument("--filter", default="")
    args = parser.parse_args()
    rows = []
    for path in sorted((ROOT / "robots").rglob("*.urdf")):
        rel = path.relative_to(ROOT / "robots").as_posix()
        if args.filter and args.filter not in rel:
            continue
        started = time.perf_counter()
        row = {"file": rel}
        try:
            tree = load_tree(path)
            robot, first_error = None, None
            for tip in urdf2dt.tip_choices(tree)[:8]:  # the same order the app tries
                try:
                    robot = urdf2dt.open_robot(path, tip=tip)
                    row["tip"] = tip
                    break
                except ValueError as exc:
                    first_error = first_error or exc
            if robot is None:
                raise first_error or ValueError("no tip")
            row["dof"] = robot.dof
            row.update(features(robot))
        except Exception as exc:  # noqa: BLE001
            row["open"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            row["trace"] = traceback.format_exc(limit=3)[-600:]
        row["seconds"] = round(time.perf_counter() - started, 2)
        rows.append(row)
        bad = {k: v for k, v in row.items() if k not in ("file", "tip", "dof", "seconds", "trace") and v != "ok"}
        print(f"{'OK  ' if not bad else 'FAIL'} {rel}  tip={row.get('tip')} dof={row.get('dof')} {row['seconds']}s"
              + ("" if not bad else "  " + "; ".join(f"{k}: {v}" for k, v in bad.items())), flush=True)
    failed = [r for r in rows if any(k not in ("file", "tip", "dof", "seconds", "trace") and v != "ok" for k, v in r.items())]
    print(f"\n{len(rows)} robots, {len(rows) - len(failed)} fully ok, {len(failed)} with a failure")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
