"""Migration between the JSON/ZIP project folders of the current app and the SQLite library.

Import uses ``urdf2dt.projects.prepare_project``, the same reader the app uses, so only
projects the app accepts enter the library. Export writes a folder that ``prepare_project``
accepts again, with the same ``project.json`` content, so a project can go back to the
current app unchanged.
"""

from __future__ import annotations

import json
import tempfile
import zipfile
from pathlib import Path

from urdf2dt.project_integrity import file_inventory
from urdf2dt.storage.errors import StorageError
from urdf2dt.storage.store import ProjectStore, SessionRecord

MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024
_MODEL_FILES = {"project.json", "source-original.urdf", "robot.urdf"}
_FOLDERS = ("materials", "sessions", "exports")


def import_legacy_project(store: ProjectStore, path: str | Path, *, robot_name: str | None = None) -> SessionRecord:
    """Read a project folder or a portable ZIP into the library; return the new session.

    The source and the presentation URDF become model versions; every other file of the
    folder is kept as a session file. Invalid projects raise ``ValueError`` (from the app's reader)
    before anything is written to the library.
    """
    from urdf2dt.projects import prepare_project

    source = Path(path)
    with tempfile.TemporaryDirectory(prefix="urdf2dt-import-") as temp:
        folder = _project_folder(source, Path(temp))
        _, data, _, _, _ = prepare_project(folder)
        source_bytes = (folder / "source-original.urdf").read_bytes()
        presentation_bytes = (folder / "robot.urdf").read_bytes()
        files = {
            p.relative_to(folder).as_posix(): p.read_bytes()
            for p in sorted(folder.rglob("*"))
            if p.is_file() and p.relative_to(folder).as_posix() not in _MODEL_FILES
        }
        payload = {k: v for k, v in data.items()}
        name = robot_name or Path(data["source_name"]).stem
        robot_id = store.add_robot(name)
        source_id = store.add_model(robot_id, "source", source_bytes)
        store.add_model(robot_id, "presentation", presentation_bytes, parent_id=source_id)
        session_id = store.add_session(robot_id, source_id, name, payload, files)
    return store.session(session_id)


def export_legacy_project(store: ProjectStore, session_id: int, destination: str | Path) -> Path:
    """Write a project folder for the current app; the destination must be new or empty."""
    target = Path(destination)
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise StorageError("Choose a new empty project folder")
    record = store.session(session_id)
    presentations = [m for m in store.model_versions(record.robot_id)
                     if m.parent_id == record.model_id and m.kind == "presentation"]
    if len(presentations) != 1:
        raise StorageError("The session needs exactly one presentation model")
    target.mkdir(parents=True, exist_ok=True)
    (target / "source-original.urdf").write_bytes(store.model_content(record.model_id))
    (target / "robot.urdf").write_bytes(store.model_content(presentations[0].id))
    for relative, digest in record.files.items():
        destination_file = (target / relative).resolve()
        if not destination_file.is_relative_to(target.resolve()):
            raise StorageError(f"Refusing to write outside the project: {relative}")
        destination_file.parent.mkdir(parents=True, exist_ok=True)
        destination_file.write_bytes(store.blob(digest))
    for name in _FOLDERS:
        (target / name).mkdir(exist_ok=True)
    data = dict(record.payload)
    if "file_sha256" in data:
        data["file_sha256"] = file_inventory(target)
    (target / "project.json").write_text(json.dumps(data, indent=2, allow_nan=False), encoding="utf-8")
    return target


def _project_folder(source: Path, temp: Path) -> Path:
    """Return the folder holding project.json; a ZIP is extracted safely into ``temp`` first."""
    if source.is_dir():
        return source
    if not source.is_file():
        raise StorageError(f"No project found at {source}")
    if source.name == "project.json":
        return source.parent
    if source.suffix.lower() != ".zip":
        raise StorageError(f"Not a project folder, project.json or ZIP: {source}")
    with zipfile.ZipFile(source) as archive:
        members = archive.infolist()
        if sum(m.file_size for m in members) > MAX_ARCHIVE_BYTES:
            raise StorageError("Project ZIP is larger than the import limit")
        for member in members:
            parts = Path(member.filename).parts
            if member.filename.startswith(("/", "\\")) or ".." in parts or Path(member.filename).drive:
                raise StorageError(f"Unsafe path in project ZIP: {member.filename}")
        archive.extractall(temp)
    candidates = sorted(temp.rglob("project.json"))
    if len(candidates) != 1:
        raise StorageError("The ZIP must contain exactly one project.json")
    return candidates[0].parent


__all__ = ["export_legacy_project", "import_legacy_project"]
