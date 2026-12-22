"""Headless URDF tree selection and local asset resolution.

Only a selected root-to-leaf path enters the serial DH editor. Other branches
are not silently fed to the serial solver. Stored selection bytes preserve visuals.
"""

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from xml.etree.ElementTree import Element, tostring

from defusedxml.ElementTree import fromstring

from urdf2dt.parser.urdf_input import URDFInput, InputPolicy


@dataclass(frozen=True)
class RobotDocument:
    """Validated rooted URDF tree with source bytes and selectable serial paths."""

    source: URDFInput
    root: Element
    paths: tuple[tuple[str, ...], ...]

    @classmethod
    def load(cls, path: str | Path) -> "RobotDocument":
        """Read bounded XML and reject invalid rooted-tree topology before path selection."""
        source = URDFInput.from_path(path)
        root = fromstring(
            source.content, forbid_dtd=True, forbid_entities=True, forbid_external=True
        )
        policy = InputPolicy()
        stack = [(root, 1)]
        count = 0
        while stack:
            node, depth = stack.pop()
            count += 1
            if count > policy.max_elements or depth > policy.max_depth:
                raise ValueError("URDF exceeds structural resource limits")
            stack.extend((child, depth + 1) for child in node)
        if root.tag != "robot":
            raise ValueError("Expected a URDF robot element")
        names = [e.get("name", "") for e in root.findall("link")]
        if not names or not all(names) or len(set(names)) != len(names):
            raise ValueError("Link names must be nonempty and unique")
        children: dict[str, list[str]] = {n: [] for n in names}
        parents: dict[str, str] = {}
        joints = set()
        for j in root.findall("joint"):
            name = j.get("name")
            p, c = j.find("parent"), j.find("child")
            if not name or name in joints or p is None or c is None:
                raise ValueError("Invalid or duplicate joint")
            joints.add(name)
            parent, child = p.get("link", ""), c.get("link", "")
            if parent not in children or child not in children or child in parents:
                raise ValueError("Invalid link reference or multiple parents")
            parents[child] = parent
            children[parent].append(child)
        roots = set(names) - set(parents)
        if len(roots) != 1:
            raise ValueError("Robot must be a rooted tree")
        paths = []
        visited = set()
        todo: list[tuple[str, tuple[str, ...]]] = [(next(iter(roots)), ())]
        while todo:
            name, prefix = todo.pop()
            if name in visited:
                raise ValueError("Cyclic robot topology")
            visited.add(name)
            current = prefix + (name,)
            if not children[name]:
                paths.append(current)
            todo.extend((c, current) for c in children[name])
        if visited != set(names):
            raise ValueError("Disconnected or cyclic robot topology")
        return cls(
            source,
            root,
            tuple(sorted(paths, key=lambda p: (-len(p), p[-1] != "tool0", p[-1]))),
        )

    def select(self, index: int) -> URDFInput:
        """Copy one zero-based root-to-leaf path, retaining visuals and source provenance."""
        if type(index) is not int or not 0 <= index < len(self.paths):
            raise ValueError(
                "chain index must be a zero-based index within the document"
            )
        path = self.paths[index]
        selected = deepcopy(self.root)
        edges = set(zip(path, path[1:]))
        for child in list(selected):
            if child.tag == "link" and child.get("name") in path:
                continue
            if child.tag == "material":
                continue
            if child.tag == "joint":
                p, c = child.find("parent"), child.find("child")
                if (
                    p is not None
                    and c is not None
                    and (p.get("link"), c.get("link")) in edges
                ):
                    continue
            selected.remove(child)
        return URDFInput(
            self.source.name,
            tostring(selected, encoding="utf-8"),
            self.source.source_path,
        )


def resolve_mesh(
    filename: str,
    urdf_path: Path,
    package_root: Path | None = None,
    packages: dict[str, str] | None = None,
    searched: list[str] | None = None,
) -> Path:
    """Resolve exact local references, including nearby ROS package layouts.

    A URDF usually lives in PACKAGE/urdf while meshes live in PACKAGE/meshes.
    Generated URDFs may instead live beside their source packages. Search named
    package paths up the containing directory hierarchy, never by mesh basename.
    Explicit package mappings and roots take precedence over discovery.
    """
    from urllib.parse import unquote

    filename = unquote(filename)
    stl_proxies = []

    def exists(candidate):
        if searched is not None:
            name = str(candidate.resolve())
            if name not in searched:
                searched.append(name)
        return candidate.is_file()

    def remember_proxy(candidate):
        # Some local collections retain OBJ references but ship only STL bodies.
        # Only an exact directory/stem match is eligible, never a basename search.
        if candidate.suffix.lower() == '.obj' and exists(candidate.with_suffix('.stl')):
            stl_proxies.append(candidate.with_suffix('.stl').resolve())
    if filename.startswith("package://"):
        relative = filename[len("package://") :]
        package, separator, local = relative.partition("/")
        if (
            not separator
            or not local
            or package in ("", ".", "..")
            or "\\" in package
            or Path(local).drive
            or Path(local).is_absolute()
            or ".." in Path(local).parts
        ):
            raise FileNotFoundError(f"Invalid local package mesh reference: {filename}")
        roots = [package_root] if package_root is not None else []
        if packages and package in packages:
            roots.insert(0, Path(packages[package]))
        for root in roots:
            assert root is not None
            for candidate in (root / relative, root / relative.split("/", 1)[-1]):
                if exists(candidate):
                    return candidate.resolve()
                remember_proxy(candidate)
            # The supplied doctor repository bundles STL_Files rather than ROS
            # package directories. Use only this explicitly selected local folder.
            stem = Path(relative).stem.replace("_", "")
            bundled = root / (stem + ".stl")
            if root.name == "STL_Files" and exists(bundled):
                return bundled.resolve()
        directory = urdf_path.resolve().parent
        named = any((a / relative).is_file() or (a.name == package and (a / local).is_file()) for a in (directory, *directory.parents))
        if not named:
            # The package folder is not here. A path like meshes/ur5/visual/base.dae in the robot's own folder is a
            # better match than a sibling folder that happens to have the same names (another version of the robot).
            tail = Path(relative).parts
            for start in range(1, len(tail) - 3):
                if exists(directory.joinpath(*tail[start:])):
                    return directory.joinpath(*tail[start:]).resolve()
        for ancestor in (directory, *directory.parents):
            candidates = [ancestor / relative]
            if ancestor.name == package:
                candidates.insert(0, ancestor / local)
            for candidate in candidates:
                if exists(candidate):
                    return candidate.resolve()
                remember_proxy(candidate)
            # Extracted repositories sometimes omit a leading monorepo path,
            # e.g. drake/manipulation/models/iiwa_description/meshes/....
            parts = Path(relative).parts
            if ancestor.name in parts:
                offset = parts.index(ancestor.name)
                candidate = ancestor.joinpath(*parts[offset + 1 :])
                if exists(candidate):
                    return candidate.resolve()
                remember_proxy(candidate)
        # Imported collections also contain renamed package directories and
        # package://visual/... shorthand. Restrict this fallback to the nearest
        # owning meshes directory and reject ambiguous model variants.
        for ancestor in (directory, *directory.parents):
            mesh_root = ancestor / "meshes"
            if not mesh_root.is_dir():
                continue
            matches = []
            if Path(local).parts[0] == "meshes":
                matches.append(ancestor / local)
            if package in ("visual", "collision"):
                matches.append(mesh_root / relative)
                matches.extend(
                    child / relative for child in mesh_root.iterdir() if child.is_dir()
                )
            matches = list(dict.fromkeys(p.resolve() for p in matches if exists(p)))
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise FileNotFoundError(
                    f"Ambiguous mesh reference {filename}: {len(matches)} model folders match; select the exact mesh or package directory."
                )
            break
    elif "://" not in filename:
        path = Path(filename)
        candidate = path if path.is_absolute() else urdf_path.parent / path
        if exists(candidate):
            return candidate.resolve()
        remember_proxy(candidate)
    proxies = list(dict.fromkeys(stl_proxies))
    if len(proxies) == 1:
        return proxies[0]
    if len(proxies) > 1:
        raise FileNotFoundError(f'Ambiguous STL substitutes for {filename}; locate the exact mesh.')
    raise FileNotFoundError(
        f"Mesh not found: {filename}. Nearby named packages were checked; select its ROS package directory or locate the mesh."
    )
