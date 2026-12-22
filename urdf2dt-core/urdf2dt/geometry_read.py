"""Shapes of each link, read from the URDF <visual> or <collision> elements (3D view, collision checks, mass estimates)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from defusedxml import ElementTree as SafeET

from urdf2dt.parser.robot_document import resolve_mesh


@dataclass(frozen=True)
class Visual:
    link: str
    kind: str                       # "mesh", "box", "cylinder", "sphere" or "unsupported"
    origin_xyz: tuple[float, float, float]
    origin_rpy: tuple[float, float, float]
    size: tuple[float, ...] = ()    # box: x y z; cylinder: radius length; sphere: radius
    mesh_path: Path | None = None
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0)  # meshes only
    note: str = ""


def _floats(text: str | None, default: tuple[float, ...]) -> tuple[float, ...]:
    return default if not text else tuple(float(v) for v in text.split())


MESH_SUFFIXES = {".stl", ".obj", ".dae"}


def read_visuals(content: bytes, urdf_path: Path | None, links: tuple[str, ...], tag: str = "visual") -> tuple[Visual, ...]:
    """Every <visual> (or <collision>, by ``tag``) of the given links, in document order. Missing or unknown geometry is reported in ``note``."""
    root = SafeET.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    wanted = set(links)
    found: list[Visual] = []
    for link in root.iter("link"):
        name = link.get("name", "")
        if name not in wanted:
            continue
        for visual in link.findall(tag):
            origin = visual.find("origin")
            xyz = _floats(origin.get("xyz") if origin is not None else None, (0.0, 0.0, 0.0))
            rpy = _floats(origin.get("rpy") if origin is not None else None, (0.0, 0.0, 0.0))
            geometry = visual.find("geometry")
            child = None if geometry is None else next(iter(geometry), None)
            if child is None:
                continue
            base: dict[str, Any] = dict(link=name, origin_xyz=xyz[:3], origin_rpy=rpy[:3])
            if child.tag == "box":
                found.append(Visual(kind="box", size=_floats(child.get("size"), (0.0, 0.0, 0.0)), **base))
            elif child.tag == "cylinder":
                found.append(Visual(kind="cylinder", size=(float(child.get("radius", 0)), float(child.get("length", 0))), **base))
            elif child.tag == "sphere":
                found.append(Visual(kind="sphere", size=(float(child.get("radius", 0)),), **base))
            elif child.tag == "mesh":
                filename = child.get("filename", "")
                path = _mesh_file(filename, urdf_path)
                if path is None or path.suffix.lower() not in MESH_SUFFIXES:
                    found.append(Visual(kind="unsupported", note=f"mesh {filename} is not an STL, OBJ or DAE file, or is missing", **base))
                else:
                    x, y, z = (_floats(child.get("scale"), (1.0,) * 3) * 3)[:3]  # one number means the same for all axes
                    found.append(Visual(kind="mesh", mesh_path=path, scale=(x, y, z), **base))
    return tuple(found)


def _mesh_file(filename: str, urdf_path: Path | None) -> Path | None:
    if urdf_path is None:
        return None
    try:
        path = resolve_mesh(filename, urdf_path)
    except (OSError, ValueError):
        return None
    return path if path.is_file() else None
