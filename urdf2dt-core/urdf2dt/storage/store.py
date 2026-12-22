"""Local project library in one SQLite file: robots, immutable model versions, sessions,
validation runs and reports. URDF and portable ZIP remain import and export formats.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Iterator, Mapping

from urdf2dt.storage.errors import StorageError
from urdf2dt.storage.schema import LATEST_VERSION, migrate


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _digest(content: bytes) -> str:
    return sha256(content).hexdigest()


def _last_id(cursor: sqlite3.Cursor) -> int:
    if cursor.lastrowid is None:
        raise StorageError("The database did not return a row id")
    return int(cursor.lastrowid)


@dataclass(frozen=True, slots=True)
class ModelRecord:
    id: int
    robot_id: int
    kind: str
    parent_id: int | None
    sha256: str
    created_at: str


@dataclass(frozen=True, slots=True)
class SessionRecord:
    id: int
    robot_id: int
    model_id: int
    name: str
    payload: dict[str, Any]
    files: dict[str, str]
    created_at: str
    updated_at: str


class ProjectStore:
    """Open (and migrate) one library file. Use as a context manager or call close()."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._connection = sqlite3.connect(self.path)
        self._connection.execute("PRAGMA foreign_keys = ON")
        self.migrations_applied = migrate(self._connection)

    @property
    def schema_version(self) -> int:
        row = self._connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "ProjectStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        self._connection.execute("BEGIN")
        try:
            yield self._connection
        except Exception:
            self._connection.execute("ROLLBACK")
            raise
        self._connection.execute("COMMIT")

    def _put_blob(self, content: bytes) -> str:
        digest = _digest(content)
        self._connection.execute(
            "INSERT OR IGNORE INTO blobs (sha256, size, body) VALUES (?, ?, ?)",
            (digest, len(content), sqlite3.Binary(content)))
        return digest

    def blob(self, digest: str) -> bytes:
        row = self._connection.execute("SELECT body FROM blobs WHERE sha256 = ?", (digest,)).fetchone()
        if row is None:
            raise StorageError(f"unknown content {digest}")
        content = bytes(row[0])
        if _digest(content) != digest:
            raise StorageError(f"stored content {digest} fails its checksum")
        return content

    def add_robot(self, name: str) -> int:
        if not name.strip():
            raise StorageError("A robot needs a name")
        cursor = self._connection.execute(
            "INSERT INTO robots (name, created_at) VALUES (?, ?)", (name, _now()))
        return _last_id(cursor)

    def add_model(self, robot_id: int, kind: str, content: bytes, parent_id: int | None = None) -> int:
        """Store a model version. The same content of the same kind returns the existing version."""
        with self._transaction() as db:
            digest = self._put_blob(content)
            row = db.execute(
                "SELECT id FROM models WHERE robot_id = ? AND kind = ? AND content_sha256 = ?",
                (robot_id, kind, digest)).fetchone()
            if row is not None:
                return int(row[0])
            cursor = db.execute(
                "INSERT INTO models (robot_id, kind, parent_id, content_sha256, created_at) "
                "VALUES (?, ?, ?, ?, ?)", (robot_id, kind, parent_id, digest, _now()))
            return _last_id(cursor)

    def model(self, model_id: int) -> ModelRecord:
        row = self._connection.execute(
            "SELECT id, robot_id, kind, parent_id, content_sha256, created_at FROM models WHERE id = ?",
            (model_id,)).fetchone()
        if row is None:
            raise StorageError(f"unknown model {model_id}")
        return ModelRecord(*row)

    def model_content(self, model_id: int) -> bytes:
        return self.blob(self.model(model_id).sha256)

    def model_versions(self, robot_id: int) -> tuple[ModelRecord, ...]:
        rows = self._connection.execute(
            "SELECT id, robot_id, kind, parent_id, content_sha256, created_at FROM models "
            "WHERE robot_id = ? ORDER BY id", (robot_id,)).fetchall()
        return tuple(ModelRecord(*row) for row in rows)

    def robots(self) -> tuple[tuple[int, str], ...]:
        return tuple((int(r[0]), r[1]) for r in self._connection.execute(
            "SELECT id, name FROM robots ORDER BY id"))

    def add_session(self, robot_id: int, model_id: int, name: str, payload: Mapping[str, Any],
                    files: Mapping[str, bytes] | None = None) -> int:
        """Store a session: its JSON payload plus any asset files, each kept by content hash."""
        if not name.strip():
            raise StorageError("A session needs a name")
        body = json.dumps(payload, indent=None, allow_nan=False, sort_keys=True)
        with self._transaction() as db:
            if db.execute("SELECT 1 FROM models WHERE id = ? AND robot_id = ?",
                          (model_id, robot_id)).fetchone() is None:
                raise StorageError("The session's model belongs to another robot")
            now = _now()
            cursor = db.execute(
                "INSERT INTO sessions (robot_id, model_id, name, payload_json, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)", (robot_id, model_id, name, body, now, now))
            session_id = _last_id(cursor)
            for path, content in (files or {}).items():
                digest = self._put_blob(content)
                db.execute("INSERT INTO session_files (session_id, path, sha256) VALUES (?, ?, ?)",
                           (session_id, path, digest))
            return session_id

    def session(self, session_id: int) -> SessionRecord:
        row = self._connection.execute(
            "SELECT id, robot_id, model_id, name, payload_json, created_at, updated_at "
            "FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise StorageError(f"unknown session {session_id}")
        files = {p: s for p, s in self._connection.execute(
            "SELECT path, sha256 FROM session_files WHERE session_id = ? ORDER BY path", (session_id,))}
        return SessionRecord(row[0], row[1], row[2], row[3], json.loads(row[4]), files, row[5], row[6])

    def sessions(self) -> tuple[SessionRecord, ...]:
        """Every session, newest first."""
        rows = self._connection.execute("SELECT id FROM sessions ORDER BY id DESC").fetchall()
        return tuple(self.session(int(r[0])) for r in rows)

    def add_note(self, session_id: int, author: str, body: str) -> int:
        self.session(session_id)
        if not body.strip():
            raise StorageError("Write something in the note first")
        return _last_id(self._connection.execute(
            "INSERT INTO notes (session_id, author, body, created_at) VALUES (?, ?, ?, ?)",
            (session_id, author.strip(), body.strip(), _now())))

    def resolve_note(self, note_id: int, resolved: bool) -> None:
        if self._connection.execute("UPDATE notes SET resolved = ? WHERE id = ?", (int(resolved), note_id)).rowcount != 1:
            raise StorageError(f"unknown note {note_id}")

    def notes(self, session_id: int) -> tuple[dict[str, Any], ...]:
        rows = self._connection.execute(
            "SELECT id, author, body, resolved, created_at FROM notes WHERE session_id = ? ORDER BY id", (session_id,))
        return tuple({"id": r[0], "author": r[1], "body": r[2], "resolved": bool(r[3]), "created_at": r[4]} for r in rows)

    def session_file(self, session_id: int, path: str) -> bytes:
        digest = self.session(session_id).files.get(path)
        if digest is None:
            raise StorageError(f"session {session_id} has no file {path}")
        return self.blob(digest)

    def add_validation_run(self, model_id: int, kind: str, config: Mapping[str, Any],
                           result: Mapping[str, Any], passed: bool, session_id: int | None = None) -> int:
        cursor = self._connection.execute(
            "INSERT INTO validation_runs (model_id, session_id, kind, config_json, result_json, passed, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (model_id, session_id, kind, json.dumps(config, allow_nan=False, sort_keys=True),
             json.dumps(result, allow_nan=False, sort_keys=True), 1 if passed else 0, _now()))
        return _last_id(cursor)

    def add_report(self, model_id: int, report_format: str, content: bytes,
                   validation_run_id: int | None = None) -> int:
        with self._transaction() as db:
            digest = self._put_blob(content)
            cursor = db.execute(
                "INSERT INTO reports (model_id, validation_run_id, format, content_sha256, created_at) "
                "VALUES (?, ?, ?, ?, ?)", (model_id, validation_run_id, report_format, digest, _now()))
            return _last_id(cursor)

    def report(self, report_id: int) -> tuple[str, bytes]:
        row = self._connection.execute(
            "SELECT format, content_sha256 FROM reports WHERE id = ?", (report_id,)).fetchone()
        if row is None:
            raise StorageError(f"unknown report {report_id}")
        return row[0], self.blob(row[1])


__all__ = ["LATEST_VERSION", "ModelRecord", "ProjectStore", "SessionRecord"]
