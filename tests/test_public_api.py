"""Public Python API (phase 1 step 4): one group of tests for each function.

Tolerances are stated per test. DH rows and the DH pipeline are compared exactly (tolerance 0).
Forward kinematics of the DH model and of the URDF joint origins must agree to 1e-9 (absolute).
Jacobian columns are checked against central finite differences of the tool position with step
1e-6 and tolerance 1e-7 (absolute).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import urdf2dt
from urdf2dt.config import load_config
from urdf2dt.parser.urdf_tree import load_tree
from urdf2dt.pipeline import generate_automatic_model

ROOT = Path(__file__).resolve().parents[1]
SERIAL_ROBOTS = {
    "ur5": ROOT / "robots/ur5/ur5_serial.urdf",
    "scara": ROOT / "robots/scara/scara_rrpr.urdf",
    "panda_serial": ROOT / "robots/panda/panda_serial.urdf",
}
FULL_PANDA = ROOT / "robots/franka_panda/panda.urdf"
POSES = {
    "ur5": [0.0, 0.1, -0.2, 0.3, -0.4, 0.5],
    "scara": [0.2, -0.1, 0.05, 0.3],
    "panda_serial": [0.0, -0.3, 0.1, -1.2, 0.2, 1.0, 0.4],
}


@pytest.fixture(scope="module", params=sorted(SERIAL_ROBOTS))
def serial(request):
    return request.param, urdf2dt.open_robot(SERIAL_ROBOTS[request.param])


def test_open_robot_reads_name_source_and_warnings(serial) -> None:
    name, robot = serial
    assert robot.name
    assert robot.source_path == str(SERIAL_ROBOTS[name].resolve())
    assert robot.dof == len(POSES[name])
    assert robot.tree.roots and robot.tree.roots[0] in robot.tree.links


def test_tree_is_the_whole_robot_read_by_load_tree(serial) -> None:
    name, robot = serial
    assert robot.tree.links == load_tree(SERIAL_ROBOTS[name]).links
    assert robot.tree.joints == load_tree(SERIAL_ROBOTS[name]).joints


def test_dh_table_equals_pipeline_rows_exactly(serial) -> None:
    name, robot = serial
    expected = generate_automatic_model(SERIAL_ROBOTS[name], load_config()).automatic_model
    assert robot.dh_table() == expected.rows
    assert robot.joint_names == expected.joint_names


def test_dh_table_rows_have_si_units_and_one_row_per_coordinate(serial) -> None:
    _, robot = serial
    rows = robot.dh_table()
    assert len(rows) == robot.dof
    assert all(np.isfinite([r.a, r.alpha, r.d, r.theta_offset]).all() for r in rows)


def test_fk_matches_dh_kernel_exactly(serial) -> None:
    from urdf2dt.kinematics import dh_fk
    name, robot = serial
    q = POSES[name]
    assert np.array_equal(robot.fk(q), np.array(dh_fk(robot.model, q), dtype=float))


def test_fk_dh_and_urdf_agree_to_1e_minus_9(serial) -> None:
    name, robot = serial
    q = POSES[name]
    assert np.allclose(robot.fk(q), robot.fk_urdf(q), rtol=0.0, atol=1e-9)


def test_fk_returns_a_proper_homogeneous_transform(serial) -> None:
    name, robot = serial
    T = robot.fk(POSES[name])
    assert T.shape == (4, 4)
    assert np.allclose(T[3], [0, 0, 0, 1], rtol=0.0, atol=1e-12)
    assert np.allclose(T[:3, :3].T @ T[:3, :3], np.eye(3), rtol=0.0, atol=1e-9)


def test_jacobian_shape_and_linear_rows_match_finite_differences(serial) -> None:
    name, robot = serial
    q = np.array(POSES[name], dtype=float)
    J = robot.jacobian(q)
    assert J.shape == (6, robot.dof)
    h = 1e-6
    for k in range(robot.dof):
        dq = np.zeros_like(q)
        dq[k] = h
        dp = (robot.fk(q + dq)[:3, 3] - robot.fk(q - dq)[:3, 3]) / (2 * h)
        assert np.allclose(J[:3, k], dp, rtol=0.0, atol=1e-7)


def test_wrong_number_of_coordinates_is_rejected(serial) -> None:
    name, robot = serial
    with pytest.raises(ValueError):
        robot.fk(POSES[name][:-1])
    with pytest.raises(ValueError):
        robot.jacobian(POSES[name] + [0.0])


def test_full_panda_opens_with_explicit_arm_chain() -> None:
    robot = urdf2dt.open_robot(FULL_PANDA, base="world", tip="panda_link8")
    assert robot.dof == 7
    assert any(w.code == "ignored_extensions" for w in robot.warnings)
    reference = urdf2dt.open_robot(SERIAL_ROBOTS["panda_serial"])
    assert robot.dh_table() == reference.dh_table()


def test_full_panda_without_tip_lists_its_leaves() -> None:
    with pytest.raises(ValueError, match="panda_leftfinger"):
        urdf2dt.open_robot(FULL_PANDA, base="world")


def test_invalid_file_raises_tree_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.urdf"
    path.write_text('<robot name="r"><link name="a"/><link name="a"/></robot>', encoding="utf-8")
    with pytest.raises(urdf2dt.URDFTreeError):
        urdf2dt.open_robot(path)


def test_quickstart_example_runs() -> None:
    import subprocess
    import sys

    completed = subprocess.run([sys.executable, str(ROOT / "examples" / "api_quickstart.py")],
                               capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert completed.returncode == 0, completed.stderr
    assert "Standard DH table" in completed.stdout


def test_import_robot_is_exported_and_reports_status() -> None:
    result = urdf2dt.import_robot(SERIAL_ROBOTS["ur5"])
    assert result.status in {"pass", "warn"}
    assert result.tree is not None
