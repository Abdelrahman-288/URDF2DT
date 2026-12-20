"""Kinematic tree model (phase 1 step 2).

Numerical comparisons are exact (tolerance 0): a serial chain read out of the tree must
give the same validated document and the same DH rows as the existing serial path.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from urdf2dt.config import load_config
from urdf2dt.dh.dh_solver import StandardDHSolver
from urdf2dt.model import Mimic, URDFTreeError
from urdf2dt.parser.urdf_parser import SerialURDFParser
from urdf2dt.parser.urdf_tree import load_tree
from urdf2dt.parser.urdf_validator import validate_urdf
from urdf2dt.pipeline import generate_automatic_model

ROOT = Path(__file__).resolve().parents[1]
SERIAL_ROBOTS = {
    "ur5": ROOT / "robots/ur5/ur5_serial.urdf",
    "scara": ROOT / "robots/scara/scara_rrpr.urdf",
    "panda_serial": ROOT / "robots/panda/panda_serial.urdf",
}
FULL_PANDA = ROOT / "robots/franka_panda/panda.urdf"

SAMPLE = """<robot name="sample">
  <link name="base"/><link name="a"/><link name="b"/><link name="c"/><link name="d"/>
  <link name="other"/><link name="other_tip"/>
  <joint name="j1" type="revolute"><parent link="base"/><child link="a"/><axis xyz="0 0 1"/>
    <limit lower="-1" upper="1" effort="1" velocity="1"/></joint>
  <joint name="fix_ab" type="fixed"><parent link="a"/><child link="b"/></joint>
  <joint name="j2" type="revolute"><parent link="b"/><child link="c"/><axis xyz="0 1 0"/>
    <limit lower="-1" upper="1" effort="1" velocity="1"/></joint>
  <joint name="j3" type="revolute"><parent link="a"/><child link="d"/><axis xyz="1 0 0"/>
    <limit lower="-2" upper="2" effort="1" velocity="1"/>
    <mimic joint="j1" multiplier="-0.5" offset="0.1"/></joint>
  <joint name="j4" type="prismatic"><parent link="other"/><child link="other_tip"/><axis xyz="0 0 1"/>
    <limit lower="0" upper="0.1" effort="1" velocity="1"/></joint>
</robot>
"""


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "robot.urdf"
    path.write_text(text, encoding="utf-8")
    return path


def _codes(error: URDFTreeError) -> set[str]:
    return {issue.code for issue in error.errors}


@pytest.mark.parametrize("name", sorted(SERIAL_ROBOTS))
def test_serial_chain_from_tree_equals_validated_document(name: str) -> None:
    path = SERIAL_ROBOTS[name]
    document = validate_urdf(path).require_valid()
    chain = load_tree(path).serial_document(document.base_link, document.tip_link)
    assert chain == document


@pytest.mark.parametrize("name", sorted(SERIAL_ROBOTS))
def test_dh_rows_from_tree_chain_match_pipeline(name: str) -> None:
    path = SERIAL_ROBOTS[name]
    config = load_config()
    expected = generate_automatic_model(path, config).automatic_model
    document = validate_urdf(path).require_valid()
    doc = load_tree(path).serial_document(None, document.tip_link)
    model = StandardDHSolver().solve(SerialURDFParser().parse(doc, config), config)
    assert model.rows == expected.rows
    assert model.base_transform == expected.base_transform
    assert model.tool_transform == expected.tool_transform


def test_full_panda_with_hand_loads_as_tree() -> None:
    tree = load_tree(FULL_PANDA)
    assert tree.roots == ("world",)
    assert len(tree.links) == 14
    assert len(tree.joints) == 13
    assert [j.name for j in tree.children("panda_link7")] == [
        "panda_joint8", "end_effector_frame_fixed_joint"]
    assert [j.child for j in tree.children("panda_link8")] == ["panda_hand"]
    assert [j.name for j in tree.children("panda_hand")] == ["panda_finger_joint1", "panda_finger_joint2"]
    arm = {f"panda_joint{i}" for i in range(1, 8)}
    assert set(tree.actuated_joint_names) == arm | {"panda_finger_joint1", "panda_finger_joint2"}
    assert "ignored_extensions" in {w.code for w in tree.warnings}


def test_panda_arm_is_a_serial_chain_inside_the_tree() -> None:
    tree = load_tree(FULL_PANDA)
    arm = tree.serial_document("world", "panda_link8")
    assert arm.tip_link == "panda_link8"
    assert len(arm.movable_joint_names) == 7
    assert "end_effector_frame" not in arm.links and "panda_hand" not in arm.links


def test_panda_arm_from_full_tree_matches_serial_reference_rows() -> None:
    config = load_config()
    reference = generate_automatic_model(SERIAL_ROBOTS["panda_serial"], config).automatic_model
    doc = load_tree(FULL_PANDA).serial_document("world", "panda_link8")
    model = StandardDHSolver().solve(SerialURDFParser().parse(doc, config), config)
    assert model.rows == reference.rows


def test_branches_fixed_mimic_and_several_roots(tmp_path: Path) -> None:
    tree = load_tree(_write(tmp_path, SAMPLE))
    assert tree.roots == ("base", "other")
    assert tree.actuated_joint_names == ("j1", "j2", "j4")
    assert [j.name for j in tree.children("a")] == ["fix_ab", "j3"]
    mimic = next(j for j in tree.joints if j.name == "j3")
    assert mimic.mimic == Mimic("j1", -0.5, 0.1)
    assert not mimic.actuated and mimic.movable


def test_path_follows_the_unique_route_across_fixed_joints(tmp_path: Path) -> None:
    tree = load_tree(_write(tmp_path, SAMPLE))
    assert [j.name for j in tree.path("base", "c")] == ["j1", "fix_ab", "j2"]


def test_serial_document_drops_branches_but_keeps_fixed_joints(tmp_path: Path) -> None:
    doc = load_tree(_write(tmp_path, SAMPLE)).serial_document(None, "c")
    assert doc.links == ("base", "a", "b", "c")
    assert [j.name for j in doc.joints] == ["j1", "fix_ab", "j2"]
    assert doc.movable_joint_names == ("j1", "j2")


def test_mimic_joint_on_serial_path_is_rejected(tmp_path: Path) -> None:
    tree = load_tree(_write(tmp_path, SAMPLE))
    with pytest.raises(URDFTreeError) as info:
        tree.serial_document("base", "d")
    assert _codes(info.value) == {"mimic_on_serial_path"}


def test_tip_not_below_base_is_rejected(tmp_path: Path) -> None:
    tree = load_tree(_write(tmp_path, SAMPLE))
    with pytest.raises(URDFTreeError) as info:
        tree.serial_document("base", "other_tip")
    assert _codes(info.value) == {"not_below_base"}


def test_unknown_link_is_rejected(tmp_path: Path) -> None:
    tree = load_tree(_write(tmp_path, SAMPLE))
    with pytest.raises(URDFTreeError) as info:
        tree.children("missing")
    assert _codes(info.value) == {"unknown_link"}


@pytest.mark.parametrize(
    ("replacement", "expected"),
    [
        # cycle: base is given a parent (c -> base) so no root remains reachable
        ('<joint name="back" type="fixed"><parent link="c"/><child link="base"/></joint>', "cycle"),
        # two parents for link c
        ('<joint name="extra" type="fixed"><parent link="other"/><child link="c"/></joint>', "multiple_parents"),
        # mimic referencing a joint that does not exist
        ('<mimic joint="nope" multiplier="1" offset="0"/>', "invalid_mimic"),
    ],
)
def test_invalid_topology_or_mimic_reference_is_rejected(tmp_path: Path, replacement: str, expected: str) -> None:
    text = SAMPLE
    if expected == "invalid_mimic":
        text = text.replace('<mimic joint="j1" multiplier="-0.5" offset="0.1"/>', replacement)
    else:
        text = text.replace("</robot>", replacement + "\n</robot>")
    with pytest.raises(URDFTreeError) as info:
        load_tree(_write(tmp_path, text))
    assert expected in _codes(info.value)


def test_mimic_chained_to_mimic_is_rejected(tmp_path: Path) -> None:
    text = SAMPLE.replace('<mimic joint="j1" multiplier="-0.5" offset="0.1"/>',
                          '<mimic joint="j3" multiplier="1" offset="0"/>')
    with pytest.raises(URDFTreeError) as info:
        load_tree(_write(tmp_path, text))
    assert _codes(info.value) == {"invalid_mimic"}


def test_external_entity_is_rejected(tmp_path: Path) -> None:
    text = '<?xml version="1.0"?><!DOCTYPE robot [<!ENTITY x SYSTEM "file:///etc/passwd">]><robot name="r">&x;</robot>'
    with pytest.raises(URDFTreeError) as info:
        load_tree(_write(tmp_path, text))
    assert _codes(info.value) == {"unsafe_xml"}
