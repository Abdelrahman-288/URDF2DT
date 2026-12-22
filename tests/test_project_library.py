"""SQLite project library and migration from JSON/ZIP projects (phase 1 step 5).

Digests are SHA-256 over exact bytes; the round-trip compares ``project.json`` as parsed
JSON (exact equality, tolerance 0). Migration reads projects through the app's own reader.
"""

from __future__ import annotations

import json
import sqlite3
import zipfile
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

import pytest

from urdf2dt.app import Application
from urdf2dt.config import load_config
from urdf2dt.parser.robot_document import RobotDocument
from urdf2dt.parser.urdf_input import URDFInput
from urdf2dt.project_integrity import file_inventory
from urdf2dt.projects import prepare_project
from urdf2dt.storage import ProjectStore, StorageError, export_legacy_project, import_legacy_project
from urdf2dt.storage.schema import LATEST_VERSION, migrate

ROOT = Path(__file__).resolve().parents[1]
UR5 = ROOT / "robots/ur5/ur5_serial.urdf"


def _accept_all(session, count: int) -> None:
    """Confirm every frame unchanged, which records real session events."""
    for i in range(1, count + 1):
        assert session.unlock_next() == i
        assert session.propose_edit(i, session.state.working_model.rows[i - 1]) is not None
        assert session.accept().valid


def build_legacy_project(folder: Path, source: Path = UR5) -> dict:
    """Write a project folder the way the app does (save_project), without the Qt editor."""
    raw = source.read_bytes()
    config = load_config()
    selected = RobotDocument.load(source).select(0)
    app = Application(URDFInput(source.name, selected.content, str(source.resolve())), config)
    _accept_all(app.session, len(app.run.automatic_model.rows))
    folder.mkdir(parents=True)
    (folder / "source-original.urdf").write_bytes(raw)
    (folder / "robot.urdf").write_bytes(raw)
    for name in ("materials", "sessions", "exports"):
        (folder / name).mkdir()
    zero = [0.0] * len(app.run.automatic_model.rows)
    data = {
        "schema_version": "1.0",
        "kind": "urdf2dt.project",
        "source_name": source.name,
        "source_path": app.run.chain.source_urdf,
        "source_sha256": sha256(raw).hexdigest(),
        "chain_index": 0,
        "configuration": asdict(app.run.config),
        "state": asdict(app.session.state),
        "events": [asdict(event) for event in app.session.events],
        "geometric_frames": list(app.session.geometric_frames),
        "overrides": {},
        "appearance": {},
        "pose": zero,
        "poses": {"zero": zero},
        "named_frames": {},
        "pose_notes": {},
        "pose_thumbnails": {},
        "texture_mappings": {},
        "package_mappings": {},
        "include_assets": True,
        "unresolved": [],
        "external_assets": False,
        "package_root": None,
        "original_source_preserved": True,
        "scope": "Kinematic project; acceptance states are not a fresh global certificate",
    }
    data["file_sha256"] = file_inventory(folder)
    text = json.dumps(data, indent=2, allow_nan=False)
    (folder / "project.json").write_text(text, encoding="utf-8")
    return json.loads(text)  # tuples become lists, as they do when the app reads the file


@pytest.fixture()
def legacy(tmp_path: Path) -> tuple[Path, dict]:
    folder = tmp_path / "legacy_ur5"
    return folder, build_legacy_project(folder)


def test_fresh_library_applies_all_migrations_once(tmp_path: Path) -> None:
    path = tmp_path / "library.sqlite"
    with ProjectStore(path) as store:
        assert store.migrations_applied == (1, 2)
        assert store.schema_version == LATEST_VERSION
    with ProjectStore(path) as store:
        assert store.migrations_applied == ()


def test_newer_schema_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "library.sqlite"
    with ProjectStore(path):
        pass
    with sqlite3.connect(path) as raw:
        raw.execute("INSERT INTO schema_migrations (version, name, applied_at) VALUES (99, 'future', 'x')")
    with pytest.raises(StorageError, match="newer"):
        ProjectStore(path)


def test_failed_migration_leaves_no_partial_schema(tmp_path: Path, monkeypatch) -> None:
    import urdf2dt.storage.schema as schema

    broken = ((1, "broken", ("CREATE TABLE ok (id INTEGER)", "CREATE TABLE ok (id INTEGER)")),)
    monkeypatch.setattr(schema, "MIGRATIONS", broken)
    monkeypatch.setattr(schema, "LATEST_VERSION", 1)
    connection = sqlite3.connect(tmp_path / "partial.sqlite")
    with pytest.raises(sqlite3.OperationalError):
        migrate(connection)
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "ok" not in tables and "schema_migrations" in tables
    assert connection.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 0


def test_model_versions_are_immutable(tmp_path: Path) -> None:
    with ProjectStore(tmp_path / "library.sqlite") as store:
        robot = store.add_robot("arm")
        model = store.add_model(robot, "source", b"<robot/>")
        with pytest.raises(sqlite3.DatabaseError, match="immutable"):
            store._connection.execute("UPDATE models SET kind = 'presentation' WHERE id = ?", (model,))
        with pytest.raises(sqlite3.DatabaseError, match="immutable"):
            store._connection.execute("DELETE FROM models WHERE id = ?", (model,))


def test_same_content_is_one_version_and_changed_content_is_another(tmp_path: Path) -> None:
    with ProjectStore(tmp_path / "library.sqlite") as store:
        robot = store.add_robot("arm")
        first = store.add_model(robot, "source", b"<robot a/>")
        again = store.add_model(robot, "source", b"<robot a/>")
        changed = store.add_model(robot, "source", b"<robot b/>", parent_id=first)
        assert again == first
        assert changed != first
        record = store.model(changed)
        assert record.sha256 == sha256(b"<robot b/>").hexdigest()
        assert record.parent_id == first
        assert store.model_content(first) == b"<robot a/>"


def test_session_must_belong_to_its_robot(tmp_path: Path) -> None:
    with ProjectStore(tmp_path / "library.sqlite") as store:
        one, two = store.add_robot("one"), store.add_robot("two")
        model = store.add_model(one, "source", b"<robot/>")
        with pytest.raises(StorageError, match="another robot"):
            store.add_session(two, model, "wrong", {})


def test_validation_run_and_report_round_trip(tmp_path: Path) -> None:
    with ProjectStore(tmp_path / "library.sqlite") as store:
        robot = store.add_robot("arm")
        model = store.add_model(robot, "source", b"<robot/>")
        run = store.add_validation_run(model, "global-fk", {"samples": 8, "seed": 1},
                                       {"max_position_error_m": 0.0}, passed=True)
        report = store.add_report(model, "html", b"<html>report</html>", validation_run_id=run)
        assert store.report(report) == ("html", b"<html>report</html>")


def test_session_files_are_stored_once_by_hash(tmp_path: Path) -> None:
    with ProjectStore(tmp_path / "library.sqlite") as store:
        robot = store.add_robot("arm")
        model = store.add_model(robot, "source", b"<robot/>")
        session = store.add_session(robot, model, "s", {"a": 1},
                                    {"meshes/a.stl": b"solid", "meshes/b.stl": b"solid"})
        record = store.session(session)
        assert record.files["meshes/a.stl"] == record.files["meshes/b.stl"]
        assert store.session_file(session, "meshes/b.stl") == b"solid"
        assert record.payload == {"a": 1}


def test_legacy_folder_round_trip_is_exact(tmp_path: Path, legacy) -> None:
    folder, original = legacy
    with ProjectStore(tmp_path / "library.sqlite") as store:
        session = import_legacy_project(store, folder)
        exported = export_legacy_project(store, session.id, tmp_path / "exported")
    assert json.loads((exported / "project.json").read_text(encoding="utf-8")) == original
    assert (exported / "source-original.urdf").read_bytes() == UR5.read_bytes()
    assert (exported / "robot.urdf").read_bytes() == UR5.read_bytes()
    assert original["events"], "the fixture must carry real session events"
    _, reread, *_ = prepare_project(exported)
    assert reread == original


def test_legacy_zip_imports_the_same_project(tmp_path: Path, legacy) -> None:
    folder, original = legacy
    archive = tmp_path / "project.zip"
    with zipfile.ZipFile(archive, "x") as out:
        for path in folder.rglob("*"):
            if path.is_file():
                out.write(path, Path("RobotProject") / path.relative_to(folder))
    with ProjectStore(tmp_path / "library.sqlite") as store:
        session = import_legacy_project(store, archive)
        assert store.session(session.id).payload == original


def test_zip_with_path_traversal_is_refused(tmp_path: Path) -> None:
    archive = tmp_path / "evil.zip"
    with zipfile.ZipFile(archive, "x") as out:
        out.writestr("../escape.txt", "x")
        out.writestr("RobotProject/project.json", "{}")
    with ProjectStore(tmp_path / "library.sqlite") as store:
        with pytest.raises(StorageError, match="Unsafe path"):
            import_legacy_project(store, archive)
        assert store.robots() == ()


def test_invalid_project_is_refused_before_anything_is_written(tmp_path: Path, legacy) -> None:
    folder, _ = legacy
    (folder / "source-original.urdf").write_bytes(UR5.read_bytes() + b"\n<!-- changed -->\n")
    with ProjectStore(tmp_path / "library.sqlite") as store:
        with pytest.raises(ValueError):
            import_legacy_project(store, folder)
        assert store.robots() == ()


def test_export_refuses_a_non_empty_folder(tmp_path: Path, legacy) -> None:
    folder, _ = legacy
    occupied = tmp_path / "occupied"
    occupied.mkdir()
    (occupied / "keep.txt").write_text("keep", encoding="utf-8")
    with ProjectStore(tmp_path / "library.sqlite") as store:
        session = import_legacy_project(store, folder)
        with pytest.raises(StorageError, match="empty"):
            export_legacy_project(store, session.id, occupied)
    assert (occupied / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_edited_model_is_a_new_version_not_an_overwrite(tmp_path: Path) -> None:
    with ProjectStore(tmp_path / "library.sqlite") as store:
        robot = store.add_robot("arm")
        base = store.add_model(robot, "source", UR5.read_bytes())
        edited = store.add_model(robot, "source", UR5.read_bytes() + b"\n", parent_id=base)
        versions = store.model_versions(robot)
        assert [v.id for v in versions] == [base, edited]
        assert store.model_content(base) == UR5.read_bytes()
