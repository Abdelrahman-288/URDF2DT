"""Load a whole URDF robot as a kinematic tree (phase 1 step 2).

Same secure XML rules as ``validate_urdf`` (defusedxml, bounded size and depth), but
branches, several roots, fixed joints and mimic joints are accepted. Unknown joint
children and top-level elements become warnings. Serial DH validation stays in
``validate_urdf``; a serial chain is read from the tree with ``serial_document``.
"""

from __future__ import annotations

from pathlib import Path
from xml.etree.ElementTree import Element, ParseError

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

from urdf2dt.dh.types import JointType
from urdf2dt.dynamics.inertia import read_inertial
from urdf2dt.model.tree import KinematicTree, Mimic, TreeJoint, URDFTreeError
from urdf2dt.parser.urdf_input import InputPolicy, URDFInput, URDFInputError, URDFIssue
from urdf2dt.parser.urdf_validator import ValidatedJoint, _joint, _numbers

_TOP_LEVEL = {"link", "joint", "material", "transmission", "gazebo", "ros2_control"}
_JOINT_TYPES = {kind.value for kind in JointType}


def load_tree(source: str | Path | URDFInput, policy: InputPolicy = InputPolicy()) -> KinematicTree:
    """Parse a URDF file or snapshot into a tree; raises URDFTreeError on invalid input."""
    try:
        snapshot = source if isinstance(source, URDFInput) else URDFInput.from_path(source, policy)
    except URDFInputError as exc:
        raise URDFTreeError((exc.issue,)) from exc
    try:
        root = SafeET.fromstring(snapshot.content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except DefusedXmlException as exc:
        raise URDFTreeError((URDFIssue("unsafe_xml", "DTD declarations, entities and external XML references are forbidden."),)) from exc
    except (ParseError, ValueError, LookupError) as exc:
        raise URDFTreeError((URDFIssue("malformed_xml", "The selected file is not well-formed XML."),)) from exc
    if root.tag != "robot":
        raise URDFTreeError((URDFIssue("invalid_robot_root", "URDF requires an unnamespaced <robot> root."),))
    errors: list[URDFIssue] = []
    warnings: list[URDFIssue] = []
    _check_budget(root, policy, errors)
    robot_name = root.get("name", "")
    if not robot_name.strip():
        errors.append(URDFIssue("missing_robot_name", "The <robot> must have a nonempty name."))
    if root.get("version", "1.0") != "1.0":
        warnings.append(URDFIssue("unsupported_version", "Only URDF format 1.0 is documented; the tree is read as 1.0."))
    for element in root:
        if element.tag not in _TOP_LEVEL:
            warnings.append(URDFIssue("ignored_element", f"Top-level <{element.tag}> is ignored by the tree model.", element.tag))
    if any(root.find(tag) is not None for tag in ("transmission", "gazebo", "ros2_control")):
        warnings.append(URDFIssue("ignored_extensions", "Simulation/control extensions are not executed or validated."))
    link_names = _names(root.findall("link"), "link", errors)
    all_joints = root.findall("joint")
    _names(all_joints, "joint", errors)
    if not link_names:
        errors.append(URDFIssue("no_links", "Robot must contain at least one <link>."))
    # Joint types outside the four URDF kinds (floating, planar) are skipped with a warning:
    # their child link then has no parent in the tree and becomes a root.
    joint_elements, skipped = [], set()
    for element in all_joints:
        if element.get("type", "") in _JOINT_TYPES:
            joint_elements.append(element)
        else:
            skipped.add(element.get("name", ""))
            warnings.append(URDFIssue("unsupported_joint_type", f"Joint '{element.get('name', '')}' has type '{element.get('type', '')}' and is skipped.", element.get("name", "")))
    joints = [j for el in joint_elements if (j := _joint(el, errors, warnings, tree=True)) is not None]
    mimics = {el.get("name", ""): _mimic(el, errors) for el in joint_elements}
    if errors:
        raise URDFTreeError(tuple(errors))
    _check_mimics(joints, mimics, skipped, warnings, errors)
    _check_topology(link_names, joints, errors)
    if errors:
        raise URDFTreeError(tuple(errors))
    tree_joints = tuple(TreeJoint(j, mimics.get(j.name)) for j in joints)
    inertials = tuple((el.get("name", ""), read_inertial(el)) for el in root.findall("link"))
    velocities, efforts = (tuple((el.get("name", ""), float(limit.get(name, "0"))) for el in joint_elements
                                 if (limit := el.find("limit")) is not None and float(limit.get(name, "0")) > 0)
                           for name in ("velocity", "effort"))
    return KinematicTree(robot_name, snapshot, tuple(link_names), tree_joints, tuple(warnings), inertials, velocities, efforts)


def _check_budget(root: Element, policy: InputPolicy, errors: list[URDFIssue]) -> None:
    stack = [(root, 1)]
    count = 0
    while stack:
        element, depth = stack.pop()
        count += 1
        if count > policy.max_elements or depth > policy.max_depth:
            errors.append(URDFIssue("xml_resource_limit", "XML exceeds the configured element count or nesting limit."))
            return
        if isinstance(element.tag, str) and element.tag.startswith(("{http://www.ros.org/wiki/xacro}", "{http://wiki.ros.org/xacro}")):
            errors.append(URDFIssue("unexpanded_xacro", "Expand Xacro into plain URDF before loading."))
        stack.extend((child, depth + 1) for child in element)


def _names(elements: list[Element], tag: str, errors: list[URDFIssue]) -> list[str]:
    names: list[str] = []
    for element in elements:
        name = element.get("name", "")
        if "${" in name or "$(" in name:
            errors.append(URDFIssue("unexpanded_xacro", f"Unexpanded substitution in {tag} name.", tag))
        if not name or any(c.isspace() for c in name):
            errors.append(URDFIssue("invalid_name", f"Each {tag} requires a nonempty name without whitespace.", tag))
        elif name in names:
            errors.append(URDFIssue("duplicate_name", f"Duplicate {tag} name '{name}'.", tag))
        else:
            names.append(name)
    return names


def _mimic(element: Element, errors: list[URDFIssue]) -> Mimic | None:
    """Parse <mimic>; references are checked later, when every joint is known."""
    node = element.find("mimic")
    if node is None:
        return None
    context = f"joint '{element.get('name', '')}' mimic"
    reference = node.get("joint", "")
    multiplier = _numbers(node.get("multiplier", "1"), 1, errors, f"{context} multiplier")
    offset = _numbers(node.get("offset", "0"), 1, errors, f"{context} offset")
    if not reference.strip():
        errors.append(URDFIssue("invalid_mimic", f"{context} requires a joint attribute.", context))
    if not reference.strip() or multiplier is None or offset is None:
        return None
    return Mimic(reference, multiplier[0], offset[0])


def _check_mimics(joints: list[ValidatedJoint], mimics: dict[str, Mimic | None], skipped: set[str],
                  warnings: list[URDFIssue], errors: list[URDFIssue]) -> None:
    by_name = {j.name: j for j in joints}
    for joint in joints:
        mimic = mimics.get(joint.name)
        if mimic is None:
            continue
        context = f"joint '{joint.name}' mimic"
        target = by_name.get(mimic.joint)
        if target is None and mimic.joint in skipped:
            # The driving joint was skipped as unsupported; this joint stays a free coordinate.
            warnings.append(URDFIssue("ignored_mimic", f"{context} follows skipped joint '{mimic.joint}'; kept as a free joint.", joint.name))
            mimics[joint.name] = None
        elif target is None:
            errors.append(URDFIssue("invalid_mimic", f"{context} references unknown joint '{mimic.joint}'.", joint.name))
        elif target.joint_type == JointType.FIXED:
            errors.append(URDFIssue("invalid_mimic", f"{context} references fixed joint '{mimic.joint}'.", joint.name))
        elif mimics.get(target.name) is not None or target.name == joint.name:
            errors.append(URDFIssue("invalid_mimic", f"{context} chains to another mimic joint; use the driving joint directly.", joint.name))


def _check_topology(links: list[str], joints: list[ValidatedJoint], errors: list[URDFIssue]) -> None:
    """Each link has at most one parent, all joints connect known links, and no cycle exists."""
    known = set(links)
    parent_of: dict[str, ValidatedJoint] = {}
    children: dict[str, list[str]] = {name: [] for name in links}
    for joint in joints:
        for name, role in ((joint.parent, "parent"), (joint.child, "child")):
            if name not in known:
                errors.append(URDFIssue("missing_link", f"Joint '{joint.name}' references missing {role} link '{name}'.", joint.name))
        if joint.parent not in known or joint.child not in known:
            continue
        if joint.child in parent_of:
            errors.append(URDFIssue("multiple_parents", f"Link '{joint.child}' has multiple parent joints.", joint.child))
            continue
        parent_of[joint.child] = joint
        children[joint.parent].append(joint.child)
    if errors:
        return
    pending = [name for name in links if name not in parent_of]
    if not pending:
        errors.append(URDFIssue("cycle", "Every link has a parent; the joint graph contains a cycle."))
        return
    reached: set[str] = set()
    while pending:
        node = pending.pop()
        reached.add(node)
        pending.extend(children[node])
    if len(reached) != len(links):
        errors.append(URDFIssue("cycle", "A directed cycle was detected in the joint graph."))
