"""Open every URDF under robots/ and run each feature on it; print one line per robot and a summary.

    python scripts/check_all_robots.py [--json out.json]

The tip is chosen the way the app chooses it when the user does not (urdf2dt.tip_choices).
Files that do not open as they are get the repairs the app would offer; the simulation uses estimated masses.
Each feature is run in isolation, so one failure does not hide the others.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")]

import urdf2dt  # noqa: E402


def features(path, robot) -> dict:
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
        "checks": lambda: _checks(robot, q),
        "motion": lambda: _motion(robot, q),
        "simulate": lambda: _simulate(path, robot),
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

    read_visuals(robot.tree.source.content, None if robot.source_path is None else Path(robot.source_path), robot.tree.links)


def _checks(robot, q) -> None:
    from urdf2dt.analysis.collision import CollisionChecker  # noqa: PLC0415

    found = CollisionChecker(robot.tree, robot.tree_pose(), 0.0).near(q, 0.01)
    assert all(np.isfinite(c.distance_m) for c in found)


def _motion(robot, q) -> None:
    from urdf2dt.motion import limits_for, trajectory  # noqa: PLC0415

    lower, upper = robot.joint_limits
    start = np.clip(np.zeros(robot.dof), lower, upper)
    if np.array_equal(start, q):  # every joint is locked by its limits
        return
    path = trajectory([start, q], *limits_for(robot))
    assert np.all(np.isfinite(robot.inverse_dynamics(path.q[1], path.qd[1], path.qdd[1])))


def _simulate(path, robot) -> None:
    from urdf2dt.dynamics.simulate import simulate  # noqa: PLC0415

    heavy = urdf2dt.open_robot(path, tip=robot.chain.tip_link, estimate_mass=True, repair=True)
    try:
        run = simulate(heavy, np.clip(np.zeros(robot.dof), *robot.joint_limits), seconds=0.05)
    except np.linalg.LinAlgError:  # a moving link with neither mass nor shape: the app says so
        return
    assert np.all(np.isfinite(run.q))


def check(path: Path) -> dict:
    started = time.perf_counter()
    row: dict = {"file": path.relative_to(ROOT / "robots").as_posix()}
    try:
        for repair in (False, True):  # the app offers the repairs when the file does not open as it is
            robot, first_error = None, None
            try:
                tips = urdf2dt.tip_choices(urdf2dt.read_tree(path, repair=repair))[:8]  # the order the app tries
            except ValueError as exc:
                tips, first_error = (), exc
            for tip in tips:
                try:
                    robot = urdf2dt.open_robot(path, tip=tip, repair=repair)
                    row["tip"] = tip
                    break
                except ValueError as exc:
                    first_error = first_error or exc
            if robot is not None:
                break
        if robot is None:
            raise first_error or ValueError("no tip")
        row["dof"], row["repaired"] = robot.dof, repair
        row.update(features(path, robot))
    except Exception as exc:  # noqa: BLE001
        row["open"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        row["trace"] = traceback.format_exc(limit=3)[-600:]
    row["seconds"] = round(time.perf_counter() - started, 2)
    return row


INFO = ("file", "tip", "dof", "repaired", "seconds", "trace")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", type=Path)
    parser.add_argument("--filter", default="")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    files = [p for p in sorted((ROOT / "robots").rglob("*.urdf")) + sorted((ROOT / "robots").rglob("robots/*.xacro"))
             if args.filter in p.relative_to(ROOT / "robots").as_posix()]
    rows = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for row in pool.map(check, files, chunksize=4):
            rows.append(row)
            bad = {k: v for k, v in row.items() if k not in INFO and v != "ok"}
            print(f"{'OK  ' if not bad else 'FAIL'} {row['file']}  tip={row.get('tip')} dof={row.get('dof')} {row['seconds']}s"
                  + ("  repaired" if row.get("repaired") else "") + ("" if not bad else "  " + "; ".join(f"{k}: {v}" for k, v in bad.items())), flush=True)
    failed = [r for r in rows if any(k not in INFO and v != "ok" for k, v in r.items())]
    print(f"\n{len(rows)} robots, {len(rows) - len(failed)} fully ok ({sum(bool(r.get('repaired')) for r in rows)} after repairs), "
          f"{len(failed)} with a failure")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
