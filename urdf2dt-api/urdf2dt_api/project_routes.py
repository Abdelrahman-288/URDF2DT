"""Routes for the project library: what is in it, old projects brought in, and review notes."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

from urdf2dt.storage.errors import StorageError
from urdf2dt.storage.legacy import import_legacy_project
from urdf2dt.storage.store import ProjectStore


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LibraryRequest(_Body):
    path: str = Field(min_length=1, max_length=4096)


class ImportRequest(LibraryRequest):
    source: str = Field(min_length=1, max_length=4096)


class NoteRequest(LibraryRequest):
    session_id: int
    author: str = Field("", max_length=100)
    body: str = Field(min_length=1, max_length=5000)


class ResolveRequest(LibraryRequest):
    note_id: int
    resolved: bool


def defaultlibrary() -> Path:
    return Path.home() / "URDF2DT" / "projects.sqlite"


@contextmanager
def library(path: str, create: bool = False) -> Iterator[ProjectStore]:
    file = Path(path)
    if not file.is_file():
        if not create:
            raise ValueError(f"Project file not found: {file}")
        if file == defaultlibrary():
            file.parent.mkdir(exist_ok=True)
        elif not file.parent.is_dir():
            raise ValueError("The folder for the project file does not exist.")
    try:
        with ProjectStore(file) as store:
            yield store
    except StorageError as exc:
        raise ValueError(str(exc)) from exc
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"Not a URDF2DT project file: {exc}") from exc


def add_project_routes(app: FastAPI) -> None:
    def listing(store: ProjectStore) -> dict[str, Any]:
        names = dict(store.robots())
        return {"path": str(store.path), "exists": True, "sessions": [{
            "id": s.id, "name": s.name, "robot": names.get(s.robot_id, ""), "updated_at": s.updated_at,
            "old_app": s.payload.get("kind") == "urdf2dt.project", "notes": list(store.notes(s.id))} for s in store.sessions()]}

    @app.get("/api/projects/default")
    def default() -> dict[str, Any]:
        return {"path": str(defaultlibrary())}

    @app.post("/api/projects/list")
    def sessions(body: LibraryRequest) -> dict[str, Any]:
        if Path(body.path) == defaultlibrary() and not defaultlibrary().is_file():
            return {"path": body.path, "exists": False, "sessions": []}  # nothing saved yet
        with library(body.path) as store:
            return listing(store)

    @app.post("/api/projects/import")
    def bring_in(body: ImportRequest) -> dict[str, Any]:
        with library(body.path, create=True) as store:
            session = import_legacy_project(store, body.source)
            return {**listing(store), "session_id": session.id}

    @app.post("/api/projects/notes")
    def note(body: NoteRequest) -> dict[str, Any]:
        with library(body.path) as store:
            store.add_note(body.session_id, body.author, body.body)
            return listing(store)

    @app.post("/api/projects/notes/resolve")
    def resolve(body: ResolveRequest) -> dict[str, Any]:
        with library(body.path) as store:
            store.resolve_note(body.note_id, body.resolved)
            return listing(store)
