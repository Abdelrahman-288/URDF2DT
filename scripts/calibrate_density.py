"""Hull density of the links that give both a mass and a shape: where dynamics/estimate.py's DENSITY comes from."""

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "urdf2dt-core"))
from urdf2dt.dynamics.estimate import estimate  # noqa: E402
from urdf2dt.dynamics.inertia import usable  # noqa: E402
from urdf2dt.parser.urdf_tree import load_tree  # noqa: E402
from urdf2dt.shapes import link_shapes  # noqa: E402

per_robot = {}
for path in sorted((ROOT / "robots").rglob("*.urdf"))[::int(sys.argv[1]) if len(sys.argv) > 1 else 1]:
    try:
        tree = load_tree(path)
        shapes = link_shapes(tree)
    except Exception:  # noqa: BLE001
        continue
    values = [usable(i).mass / e.mass for n, i in tree.inertials
              if usable(i).mass > 0.05 and n in shapes and (e := estimate(shapes[n], 1.0)) and e.mass > 1e-6]
    if values:
        per_robot[tree.robot_name] = float(np.median(values))  # one vote per robot name, not per link or copy
found = np.array(sorted(per_robot.values()))
print(f"{len(found)} robots; kg/m^3 at 10/25/50/75/90%: {np.percentile(found, [10, 25, 50, 75, 90]).round()}")
