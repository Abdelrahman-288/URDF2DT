"""Fix common mistakes in a URDF file, and say exactly what was changed.

Nothing is repaired unless the caller asks, and the file on disk is never written: the repaired copy is
what the robot is opened from. Mistakes that would need a guess about geometry are not touched.
"""

from __future__ import annotations

import re
from math import isfinite
from pathlib import Path
from xml.etree.ElementTree import Element, ParseError, SubElement, tostring

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

from urdf2dt.parser.urdf_input import URDFInput, URDFInputError, URDFIssue
from urdf2dt.parser.xacro_expand import expand_xacro

_UNKNOWN_PREFIX = re.compile(rb"<(/?)([A-Za-z_][\w.-]*):([\w.-]+)")


def repair_urdf(source: str | Path | URDFInput) -> tuple[URDFInput, tuple[URDFIssue, ...]]:
    """(the repaired copy, one note per fix); the input is returned unchanged when nothing can be fixed."""
    snapshot = source if isinstance(source, URDFInput) else URDFInput.from_path(source)
    notes: list[URDFIssue] = []

    def note(message: str, element: str = "") -> None:
        notes.append(URDFIssue("repaired", f"Repaired: {message}", element))

    content = snapshot.content
    try:
        root = _parse(content)
    except ParseError as exc:
        if "unbound prefix" not in str(exc):
            return snapshot, ()
        content = _bind_prefixes(content)  # tags such as <xacro:...> or <sensor:...> without their declaration
        try:
            root = _parse(content)
        except (ParseError, DefusedXmlException, ValueError):
            return snapshot, ()
        note("declared the XML prefixes the file uses but never defines.")
    except (DefusedXmlException, ValueError):
        return snapshot, ()

    if any("xacro" in str(e.tag) for e in root) and snapshot.source_path:
        try:
            root = _parse(expand_xacro(snapshot.source_path).content)
            note("expanded the xacro parts that were left in the file.")
        except URDFInputError:
            pass  # reported as unexpanded, or left out below
    for element in [e for e in root if isinstance(e.tag, str) and e.tag.startswith("{")]:
        root.remove(element)
        note(f"left out <{element.tag.split('}')[-1]}>, which is not part of URDF.")
    if not root.get("name", "").strip():
        root.set("name", Path(snapshot.name).stem or "robot")
        note(f"the robot had no name; it is called '{root.get('name')}'.")
    for tag in ("link", "joint"):
        seen: dict[str, Element] = {}
        for element in root.findall(tag):
            name = element.get("name", "")
            if name in seen:
                root.remove(element)
                note(f"left out the second {tag} named '{name}'.", name)
            seen.setdefault(name, element)
    links = {e.get("name", "") for e in root.findall("link")}
    fixed = {e.get("name", "") for e in root.findall("joint") if e.get("type") == "fixed"}
    for joint in root.findall("joint"):
        _repair_joint(joint, note)
        mimic = joint.find("mimic")
        if mimic is not None and mimic.get("joint") in fixed and not (_number(mimic.get("offset", "0")) or 0.0):
            joint.remove(mimic)
            joint.set("type", "fixed")
            note(f"joint '{joint.get('name')}' follows '{mimic.get('joint')}', which cannot move, so it is fixed too.", joint.get("name", ""))
        for end in ("parent", "child"):
            reference = joint.find(end)
            link = "" if reference is None else reference.get("link", "")
            if link and link not in links:
                SubElement(root, "link", {"name": link})
                links.add(link)
                note(f"added the missing link '{link}' as an empty link (joint '{joint.get('name')}' needs it).", link)
    if not notes:
        return snapshot, ()
    return URDFInput(snapshot.name, tostring(root, encoding="utf-8"), snapshot.source_path), tuple(notes)


def _repair_joint(joint: Element, note) -> None:
    name = joint.get("name", "")
    axis = joint.find("axis")
    if axis is not None and not _is_vector(axis.get("xyz")):
        joint.remove(axis)
        used = "" if joint.get("type") == "fixed" else "; check its direction of motion"
        note(f"joint '{name}' had an unreadable axis '{axis.get('xyz')}'; the URDF default (x) is used{used}.", name)
    limit = joint.find("limit")
    if limit is None:
        return
    for attribute in ("effort", "velocity"):
        if (_number(limit.get(attribute)) or 0.0) < 0:
            del limit.attrib[attribute]
            note(f"joint '{name}' had a negative {attribute} limit; it is ignored.", name)
    lower, upper = _number(limit.get("lower")), _number(limit.get("upper"))
    if lower is not None and upper is not None and lower > upper:
        limit.set("lower", repr(upper))
        limit.set("upper", repr(lower))
        note(f"joint '{name}' had its lower and upper limits the wrong way round; they are swapped.", name)


def _parse(content: bytes) -> Element:
    return SafeET.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)


def _bind_prefixes(content: bytes) -> bytes:
    declared = set(re.findall(rb"xmlns:([\w.-]+)", content))
    missing = sorted({m[1] for m in _UNKNOWN_PREFIX.findall(content)} - declared - {b"xml"})
    extra = b"".join(b' xmlns:%s="urn:undeclared:%s"' % (p, p) for p in missing)
    return re.sub(rb"<robot\b", lambda m: m.group(0) + extra, content, count=1)


def _number(text: str | None) -> float | None:
    try:
        value = float(text) if text is not None else None
    except ValueError:
        return None
    return value if value is not None and isfinite(value) else None


def _is_vector(text: str | None) -> bool:
    values = [_number(part) for part in (text or "").split()]
    return len(values) == 3 and None not in values and any(values)
