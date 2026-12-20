"""Workspace sampling (phase 2 step 3): correctness, reproducibility and storage.

Tolerances are stated per test. Batched positions and manipulability must equal the scalar
code at 1e-12 (absolute, relative for the measure). A saved and reloaded sample must be bit-equal.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import urdf2dt
from urdf2dt.analysis.manipulability import manipulability
from urdf2dt.analysis.workspace import WORKSPACE_FORMAT, WorkspaceSample, sample_workspace
from urdf2dt.storage import ProjectStore

ROOT = Path(__file__).resolve().parents[1]
UR5 = ROOT / "robots/ur5/ur5_serial.urdf"
SCARA = ROOT / "robots/scara/scara_rrpr.urdf"


@pytest.fixture(scope="module")
def ur5():
    return urdf2dt.open_robot(UR5)


def test_samples_match_scalar_fk_and_manipulability(ur5) -> None:
    sample = ur5.sample_workspace(40, seed=5, batch_size=16)
    for index in range(0, len(sample), 7):
        q = sample.joints[index]
        assert np.allclose(sample.points[index], ur5.fk(q)[:3, 3], rtol=0, atol=1e-12)
        measure = manipulability(ur5.jacobian(q))
        assert sample.manipulability[index] == pytest.approx(measure.yoshikawa, rel=1e-12)
        assert sample.smallest_singular_value[index] == pytest.approx(
            measure.smallest_singular_value, rel=1e-12, abs=1e-15)
        assert bool(sample.singular[index]) == measure.singular


def test_samples_lie_within_joint_limits(ur5) -> None:
    sample = ur5.sample_workspace(2000, seed=1)
    lower, upper = ur5.joint_limits
    assert np.all(sample.joints >= lower) and np.all(sample.joints <= upper)


def test_tool_stays_within_the_arm_reach(ur5) -> None:
    sample = ur5.sample_workspace(2000, seed=2)
    assert np.all(np.linalg.norm(sample.points, axis=1) < 1.2)  # UR5 reach is about 0.85 m


def test_same_seed_same_samples_and_batch_size_does_not_change_them(ur5) -> None:
    first = sample_workspace(ur5.model, *ur5.joint_limits, 500, seed=9, batch_size=500)
    second = sample_workspace(ur5.model, *ur5.joint_limits, 500, seed=9, batch_size=37)
    other = sample_workspace(ur5.model, *ur5.joint_limits, 500, seed=10)
    assert np.array_equal(first.joints, second.joints)
    assert np.array_equal(first.points, second.points)
    assert np.array_equal(first.manipulability, second.manipulability)
    assert not np.array_equal(first.joints, other.joints)


def test_unlimited_joints_are_sampled_on_minus_pi_to_pi() -> None:
    scara = urdf2dt.open_robot(SCARA)
    lower, upper = scara.joint_limits
    assert np.isinf(lower[3]) and np.isinf(upper[3])  # the fourth SCARA joint is continuous
    assert np.all(np.isfinite(lower[:3])) and np.all(np.isfinite(upper[:3]))
    sample = scara.sample_workspace(1000, seed=3)
    assert np.all(sample.joints[:, 3] >= -np.pi) and np.all(sample.joints[:, 3] <= np.pi)
    assert np.all(sample.joints[:, :3] >= lower[:3]) and np.all(sample.joints[:, :3] <= upper[:3])


def test_invalid_arguments_are_refused(ur5) -> None:
    with pytest.raises(ValueError):
        ur5.sample_workspace(0)
    with pytest.raises(ValueError):
        ur5.sample_workspace(10, batch_size=0)
    with pytest.raises(ValueError):
        sample_workspace(ur5.model, np.zeros(2), np.ones(2), 10)


def test_saved_workspace_round_trips_through_storage(tmp_path: Path, ur5) -> None:
    sample = ur5.sample_workspace(300, seed=4)
    with ProjectStore(tmp_path / "library.sqlite") as store:
        robot_id = store.add_robot("ur5")
        model_id = store.add_model(robot_id, "source", ur5.source_path.encode())
        report_id = store.add_report(model_id, WORKSPACE_FORMAT, sample.to_npz_bytes())
        fmt, content = store.report(report_id)
    assert fmt == WORKSPACE_FORMAT
    loaded = WorkspaceSample.from_npz_bytes(content)
    assert loaded.seed == sample.seed == 4
    for name in ("joints", "points", "manipulability", "smallest_singular_value", "singular"):
        assert np.array_equal(getattr(loaded, name), getattr(sample, name)), name
    assert len(loaded) == 300
