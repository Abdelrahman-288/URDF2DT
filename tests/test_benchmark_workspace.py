"""Benchmark: 100,000 UR5 workspace samples in a few seconds (plan 4f.7).

Runs with ``pytest -m benchmark``. The bound is generous so slow CI runners do not fail;
the measured time is printed as ``workspace_100k_seconds`` (run with ``-s`` to see it).
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

import urdf2dt

ROOT = Path(__file__).resolve().parents[1]
UR5 = ROOT / "robots/ur5/ur5_serial.urdf"


@pytest.mark.benchmark
def test_ur5_100000_workspace_samples() -> None:
    robot = urdf2dt.open_robot(UR5)
    start = time.perf_counter()
    sample = robot.sample_workspace(100_000, seed=0)
    elapsed = time.perf_counter() - start
    print(f"workspace_100k_seconds={elapsed:.3f}")  # shown with pytest -s
    assert len(sample) == 100_000
    assert elapsed < 10.0, f"100,000 samples took {elapsed:.2f} s"
