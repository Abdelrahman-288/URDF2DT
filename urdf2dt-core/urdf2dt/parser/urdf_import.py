"""Robust import of one URDF file into a kinematic tree (phase 1 step 3).

Each file ends as pass, warn or fail. Warnings cover parts this model does not use:
meshes it cannot find or whose format is not STL, DAE or OBJ, ignored link children,
skipped joint types and missing position limits. Only structural problems fail.
Xacro macros are not expanded in this build, so such files fail with
``unexpanded_xacro``; expansion is a separate step.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from defusedxml import ElementTree as SafeET
from xml.etree.ElementTree import Element

from urdf2dt.model.tree import KinematicTree, URDFTreeError
from urdf2dt.parser.robot_document import resolve_mesh
from urdf2dt.parser.urdf_input import InputPolicy, URDFInput, URDFInputError, URDFIssue
from urdf2dt.parser.urdf_tree import load_tree

MESH_SUFFIXES = (".stl", ".dae", ".obj")
_LINK_CHILDREN = {"inertial", "visual", "collision"}


@dataclass(frozen=True, slots=True)
class ImportResult:
    """Outcome for one file; ``tree`` is present unless the file failed."""

    path: str
    tree: KinematicTree | None = None
    errors: tuple[URDFIssue, ...] = ()
    warnings: tuple[URDFIssue, ...] = ()

    @property
    def status(self) -> str:
        """``pass`` (no warnings), ``warn`` (loaded with warnings) or ``fail``."""
        if self.errors or self.tree is None:
            return "fail"
        return "warn" if self.warnings else "pass"


def import_robot(path: str | Path, policy: InputPolicy = InputPolicy()) -> ImportResult:
    """Read, check and load one URDF file. Never raises for bad input; returns fail instead."""
    selected = str(path)
    try:
        source = URDFInput.from_path(path, policy)
    except URDFInputError as exc:
        return ImportResult(selected, None, (exc.issue,))
    try:
        tree = load_tree(source, policy)
    except URDFTreeError as exc:
        return ImportResult(selected, None, exc.errors)
    root = SafeET.fromstring(source.content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    extra = _mesh_warnings(root, source.source_path or selected) + _link_warnings(root)
    return ImportResult(selected, tree, (), tuple(tree.warnings) + tuple(extra))


def _mesh_warnings(root: Element, urdf_path: str) -> list[URDFIssue]:
    """One warning per distinct mesh reference; resolution follows the mesh rules in robot_document."""
    warnings: list[URDFIssue] = []
    seen: set[str] = set()
    for mesh in root.iter("mesh"):
        filename = mesh.get("filename", "")
        if filename in seen:
            continue
        seen.add(filename)
        if not filename.strip():
            warnings.append(URDFIssue("mesh_missing_filename", "A <mesh> has no filename; it is not drawn.", ""))
            continue
        target = filename[len("file://"):] if filename.startswith("file://") else filename
        try:
            resolved = resolve_mesh(target, Path(urdf_path))
        except (FileNotFoundError, ValueError):
            warnings.append(URDFIssue("mesh_not_found", f"Mesh not found: {filename}.", filename))
            continue
        if resolved.suffix.lower() not in MESH_SUFFIXES:
            warnings.append(URDFIssue("mesh_format_unsupported", f"Mesh {filename} is not STL, DAE or OBJ.", filename))
    return warnings


def _link_warnings(root: Element) -> list[URDFIssue]:
    """Link children the tree model does not use (for example gazebo or transmission), once per tag."""
    tags = sorted({child.tag for link in root.findall("link") for child in link} - _LINK_CHILDREN)
    return [URDFIssue("ignored_element", f"<{tag}> inside <link> is ignored by the tree model.", tag) for tag in tags]
