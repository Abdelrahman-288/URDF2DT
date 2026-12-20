"""Quick start for the urdf2dt Python API: open a robot, read its DH table, FK and Jacobian.

Run from the repository root:

    .venv312\\Scripts\\python.exe examples\\api_quickstart.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "urdf2dt-core"))  # lets the script run without installing the package

import urdf2dt  # noqa: E402


def main() -> None:
    robot = urdf2dt.open_robot(ROOT / "robots" / "ur5" / "ur5_serial.urdf")
    print(f"{robot.name}: {robot.dof} DH coordinates, chain {robot.chain.base_link} -> {robot.chain.tip_link}")

    print("\nStandard DH table (a, alpha, d, theta offset; metres and radians):")
    for row in robot.dh_table():
        print(f"  {row.joint_name:<16} {row.a:9.4f} {row.alpha:9.4f} {row.d:9.4f} {row.theta_offset:9.4f}")

    q = [0.0, -np.pi / 2, np.pi / 2, 0.0, 0.0, 0.0]
    print("\nTool pose at q =", np.round(q, 4).tolist())
    print(np.array2string(robot.fk(q), precision=4, suppress_small=True))

    J = robot.jacobian(q)
    print(f"\nGeometric Jacobian: shape {J.shape}; linear rows first, base frame.")

    tree = robot.tree
    print(f"\nWhole-robot tree: roots {tree.roots}, {len(tree.links)} links, {len(tree.joints)} joints.")

    panda = urdf2dt.open_robot(ROOT / "robots" / "franka_panda" / "panda.urdf", base="world", tip="panda_link8")
    print(f"Panda arm chain from the full model: {panda.dof} coordinates.")
    print(f"Import warnings for the full Panda: {sorted({w.code for w in panda.warnings})}")


if __name__ == "__main__":
    main()
