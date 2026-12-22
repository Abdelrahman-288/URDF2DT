"""SQLite schema for the local project library, applied as ordered migrations (phase 1 step 5).

Model versions are immutable: a trigger rejects UPDATE and DELETE on ``models``. Every stored
file (model text, project asset, report) is kept once in ``blobs`` under its SHA-256, so two
identical files never take two rows.
"""

from __future__ import annotations

import sqlite3

from urdf2dt.storage.errors import StorageError

_V1 = (
    """CREATE TABLE blobs (
        sha256 TEXT PRIMARY KEY,
        size INTEGER NOT NULL CHECK (size >= 0),
        body BLOB NOT NULL
    )""",
    """CREATE TABLE robots (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL CHECK (length(name) > 0),
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE models (
        id INTEGER PRIMARY KEY,
        robot_id INTEGER NOT NULL REFERENCES robots(id),
        kind TEXT NOT NULL CHECK (kind IN ('source', 'presentation')),
        parent_id INTEGER REFERENCES models(id),
        content_sha256 TEXT NOT NULL REFERENCES blobs(sha256),
        created_at TEXT NOT NULL,
        UNIQUE (robot_id, kind, content_sha256)
    )""",
    """CREATE TRIGGER models_no_update BEFORE UPDATE ON models
        BEGIN SELECT RAISE(ABORT, 'model versions are immutable'); END""",
    """CREATE TRIGGER models_no_delete BEFORE DELETE ON models
        BEGIN SELECT RAISE(ABORT, 'model versions are immutable'); END""",
    """CREATE TABLE sessions (
        id INTEGER PRIMARY KEY,
        robot_id INTEGER NOT NULL REFERENCES robots(id),
        model_id INTEGER NOT NULL REFERENCES models(id),
        name TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",
    """CREATE TABLE session_files (
        session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        path TEXT NOT NULL,
        sha256 TEXT NOT NULL REFERENCES blobs(sha256),
        PRIMARY KEY (session_id, path)
    )""",
    """CREATE TABLE validation_runs (
        id INTEGER PRIMARY KEY,
        model_id INTEGER NOT NULL REFERENCES models(id),
        session_id INTEGER REFERENCES sessions(id),
        kind TEXT NOT NULL,
        config_json TEXT NOT NULL,
        result_json TEXT NOT NULL,
        passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
        created_at TEXT NOT NULL
    )""",
    """CREATE TABLE reports (
        id INTEGER PRIMARY KEY,
        model_id INTEGER NOT NULL REFERENCES models(id),
        validation_run_id INTEGER REFERENCES validation_runs(id),
        format TEXT NOT NULL,
        content_sha256 TEXT NOT NULL REFERENCES blobs(sha256),
        created_at TEXT NOT NULL
    )""",
)

_V2 = (
    """CREATE TABLE notes (
        id INTEGER PRIMARY KEY,
        session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        author TEXT NOT NULL,
        body TEXT NOT NULL CHECK (length(body) > 0),
        resolved INTEGER NOT NULL DEFAULT 0 CHECK (resolved IN (0, 1)),
        created_at TEXT NOT NULL
    )""",
)

# Ordered; a database with an unknown newer version is refused, never downgraded.
MIGRATIONS: tuple[tuple[int, str, tuple[str, ...]], ...] = (
    (1, "initial schema: robots, models, sessions, validation runs, reports", _V1),
    (2, "review notes on sessions", _V2),
)
LATEST_VERSION = MIGRATIONS[-1][0]


def migrate(connection: sqlite3.Connection) -> tuple[int, ...]:
    """Apply pending migrations in one transaction each; return the versions applied now."""
    connection.isolation_level = None
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
    applied = {row[0] for row in connection.execute("SELECT version FROM schema_migrations")}
    if applied and max(applied) > LATEST_VERSION:
        raise StorageError(f"database schema version {max(applied)} is newer than {LATEST_VERSION}")
    done: list[int] = []
    for version, name, statements in MIGRATIONS:
        if version in applied:
            continue
        connection.execute("BEGIN")
        try:
            for statement in statements:
                connection.execute(statement)
            connection.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, datetime('now'))",
                (version, name))
            connection.execute("COMMIT")
        except Exception:
            connection.execute("ROLLBACK")
            raise
        done.append(version)
    return tuple(done)
