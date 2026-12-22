"""Change lengths, limits and masses of a robot and get the changed URDF back; the file on disk is not touched."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Iterable
from xml.etree.ElementTree import Element, SubElement, tostring

from defusedxml import ElementTree as SafeET

from urdf2dt.parser.urdf_input import URDFInput, URDFIssue

JOINT_FIELDS = ("x", "y", "z", "lower", "upper", "velocity", "effort")


@dataclass(frozen=True)
class Edit:
    """``element`` is a joint (x, y, z: metres from the parent; lower, upper, velocity, effort) or a link (mass, kg)."""

    element: str
    field: str
    value: float


def apply_edits(source: URDFInput, edits: Iterable[Edit]) -> tuple[URDFInput, tuple[URDFIssue, ...]]:
    root = SafeET.fromstring(source.content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    joints = {e.get("name", ""): e for e in root.findall("joint")}
    links = {e.get("name", ""): e for e in root.findall("link")}
    notes = []
    for edit in edits:
        if not isfinite(edit.value):
            raise ValueError(f"the new {edit.field} of '{edit.element}' is not a number")
        if edit.field == "mass" and edit.element in links:
            before = _set_mass(links[edit.element], edit)
        elif edit.field in JOINT_FIELDS and edit.element in joints:
            before = _set_joint(joints[edit.element], edit)
        else:
            raise ValueError(f"cannot change '{edit.field}' of '{edit.element}'")
        notes.append(URDFIssue("edited", f"Changed in this app: {edit.field} of '{edit.element}' from {before:g} to {edit.value:g}.", edit.element))
    if not notes:
        return source, ()
    return URDFInput(source.name, tostring(root, encoding="utf-8"), source.source_path), tuple(notes)


def _set_joint(joint: Element, edit: Edit) -> float:
    value = repr(float(edit.value))
    if edit.field in "xyz":
        origin = joint.find("origin")
        if origin is None:
            origin = SubElement(joint, "origin")
        xyz = (origin.get("xyz") or "0 0 0").split()
        before = float(xyz["xyz".index(edit.field)])
        xyz["xyz".index(edit.field)] = value
        origin.set("xyz", " ".join(xyz))
        return before
    if joint.get("type") not in ("revolute", "prismatic", "continuous"):
        raise ValueError(f"joint '{edit.element}' does not move, so it has no limits")
    if edit.field in ("lower", "upper") and joint.get("type") == "continuous":
        raise ValueError(f"joint '{edit.element}' turns without end, so it has no lower or upper limit")
    if edit.field in ("velocity", "effort") and edit.value <= 0:
        raise ValueError(f"the {edit.field} limit of '{edit.element}' must be above zero")
    limit = joint.find("limit")
    if limit is None:
        limit = SubElement(joint, "limit", {"effort": "0", "velocity": "0"})
    before = float(limit.get(edit.field, "0"))
    limit.set(edit.field, value)
    return before


def _set_mass(link: Element, edit: Edit) -> float:
    inertial = link.find("inertial")
    mass = None if inertial is None else inertial.find("mass")
    before = 0.0 if mass is None else float(mass.get("value", "0"))
    if inertial is None or mass is None or before <= 0:
        raise ValueError(f"link '{edit.element}' has no mass in the file, so there is no inertia to scale with it")
    if edit.value <= 0:
        raise ValueError(f"the mass of '{edit.element}' must be above zero")
    mass.set("value", repr(float(edit.value)))
    inertia = inertial.find("inertia")
    if inertia is not None:  # the same shape in a heavier or lighter material
        for name in ("ixx", "iyy", "izz", "ixy", "ixz", "iyz"):
            if name in inertia.attrib:
                inertia.set(name, repr(float(inertia.attrib[name]) * edit.value / before))
    return before
