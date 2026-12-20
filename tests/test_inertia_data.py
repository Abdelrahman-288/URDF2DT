"""Link inertial data: parsing and physical checks (phase 3, step 1). Warnings, never crashes."""

from __future__ import annotations

import numpy as np
import pytest

from urdf2dt.dynamics.inertia import LinkInertia, check_inertia, usable
from urdf2dt.model.tree import KinematicTree  # noqa: F401  (imported for the tree field)
from urdf2dt.parser.urdf_tree import load_tree


def _robot(link_body: str) -> str:
    return f'<?xml version="1.0"?><robot name="r"><link name="base"/><link name="l1">{link_body}</link>' \
           f'<joint name="j" type="revolute"><parent link="base"/><child link="l1"/>' \
           f'<axis xyz="0 0 1"/><limit lower="-1" upper="1" effort="1" velocity="1"/></joint></robot>'


def _codes(body: str, tmp_path) -> set[str]:
    path = tmp_path / "r.urdf"
    path.write_text(_robot(body), encoding="utf-8")
    inertia = load_tree(str(path)).inertia_of("l1")
    return {issue.code for issue in check_inertia("l1", inertia)}


GOOD = ('<inertial><origin xyz="0.1 0 0" rpy="0 0 0"/><mass value="2"/>'
        '<inertia ixx="0.02" ixy="0" ixz="0" iyy="0.03" iyz="0" izz="0.04"/></inertial>')


def test_valid_inertia_has_no_issues(tmp_path):
    assert _codes(GOOD, tmp_path) == set()


def test_missing_inertial_is_reported(tmp_path):
    assert _codes("", tmp_path) == {"inertial_missing"}


def test_non_numeric_mass_is_reported_and_zeroed(tmp_path):
    body = GOOD.replace('value="2"', 'value="abc"')
    assert _codes(body, tmp_path) == {"inertial_invalid_number"}
    assert usable(load_tree_inertia(tmp_path, body)).mass == 0.0


def test_negative_mass_is_zeroed(tmp_path):
    body = GOOD.replace('value="2"', 'value="-1"')
    assert _codes(body, tmp_path) == {"mass_negative"}


def test_zero_inertia_with_mass_is_reported(tmp_path):
    body = GOOD.replace('ixx="0.02" ixy="0" ixz="0" iyy="0.03" iyz="0" izz="0.04"',
                        'ixx="0" ixy="0" ixz="0" iyy="0" iyz="0" izz="0"')
    assert _codes(body, tmp_path) == {"inertia_zero"}


def test_not_positive_definite_is_reported(tmp_path):
    body = GOOD.replace('iyy="0.03"', 'iyy="-0.03"')
    assert "inertia_not_positive_definite" in _codes(body, tmp_path)


def test_triangle_inequality_is_reported(tmp_path):
    # Principal moments 0.01, 0.01, 0.5: 0.01 + 0.01 < 0.5.
    body = GOOD.replace('ixx="0.02" ixy="0" ixz="0" iyy="0.03" iyz="0" izz="0.04"',
                        'ixx="0.01" ixy="0" ixz="0" iyy="0.01" iyz="0" izz="0.5"')
    assert _codes(body, tmp_path) == {"inertia_triangle_violated"}


def test_rotated_inertial_origin_rotates_the_inertia(tmp_path):
    body = GOOD.replace('<origin xyz="0.1 0 0" rpy="0 0 0"/>', '<origin xyz="0 0 0" rpy="0 0 1.5707963267948966"/>') \
               .replace('ixx="0.02" ixy="0" ixz="0" iyy="0.03" iyz="0" izz="0.04"',
                        'ixx="0.02" ixy="0" ixz="0" iyy="0.05" iyz="0" izz="0.04"')
    inertia = load_tree_inertia(tmp_path, body)
    expected = np.diag([0.05, 0.02, 0.04])
    assert np.allclose(inertia.inertia_matrix(), expected, atol=1e-12)


def load_tree_inertia(tmp_path, body: str) -> LinkInertia:
    path = tmp_path / "x.urdf"
    path.write_text(_robot(body), encoding="utf-8")
    return load_tree(str(path)).inertia_of("l1")


@pytest.mark.parametrize("body", ["", GOOD.replace('value="2"', 'value="abc"')])
def test_invalid_data_loads_without_crash(tmp_path, body):
    path = tmp_path / "y.urdf"
    path.write_text(_robot(body), encoding="utf-8")
    tree = load_tree(str(path))
    assert tree.links == ("base", "l1")
