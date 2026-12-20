"""Regression tests: the DH kernel must reproduce the stored reference snapshots.

Tolerance: absolute 1e-12 on every number (DH rows, transforms, FK and Jacobians).
Snapshots come from tests/reference/generate_snapshots.py and must not be
regenerated unless a change in a number has been approved.
"""

import json
import math
from pathlib import Path

import pytest

from tests.reference.generate_snapshots import ABS_TOL, ROBOTS, SNAPSHOT_DIR, snapshot


def _compare(actual, expected, path="root"):
    if isinstance(expected, float) or isinstance(actual, float):
        assert isinstance(actual, (int, float)) and not isinstance(actual, bool), path
        assert math.isclose(actual, expected, rel_tol=0.0, abs_tol=ABS_TOL), f"{path}: {actual} != {expected}"
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected), f"{path}: length"
        for index, (a, e) in enumerate(zip(actual, expected)):
            _compare(a, e, f"{path}[{index}]")
    elif isinstance(expected, dict):
        assert actual.keys() == expected.keys(), f"{path}: keys"
        for key in expected:
            _compare(actual[key], expected[key], f"{path}.{key}")
    else:
        assert actual == expected, f"{path}: {actual!r} != {expected!r}"


@pytest.mark.parametrize("name", sorted(ROBOTS))
def test_kernel_reproduces_reference_snapshot(name):
    expected = json.loads((SNAPSHOT_DIR / f"{name}.json").read_text(encoding="utf-8"))
    assert expected["source"] == ROBOTS[name]
    assert (Path(__file__).resolve().parents[1] / expected["source"]).exists()
    _compare(snapshot(expected["source"]), expected)


def test_panda_serial_is_a_serial_arm_to_the_flange():
    from urdf2dt.pipeline import generate_automatic_model

    result = generate_automatic_model(Path(__file__).resolve().parents[1] / ROBOTS["panda"])
    assert result.chain.base_link == "world"
    assert result.chain.tip_link == "panda_link8"
    assert len(result.automatic_model.rows) == 7
    assert "panda_hand" not in {j.child_link for j in result.chain.joints}
