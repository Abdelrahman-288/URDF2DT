"""Headless batch kinematic/asset checks; no later-stage physical models."""

from pathlib import Path
from typing import Any
from urdf2dt.app import Application
from urdf2dt.parser.robot_document import RobotDocument
from urdf2dt.dh.global_validation import validate_global_fk
from urdf2dt.visualization.assets import describe


def batch_check(paths):
    records = []
    for filename in paths:
        record: dict[str, Any] = {
            "file": str(filename),
            "valid": False,
            "paths": [],
            "assets": [],
        }
        try:
            filename = Path(filename)
            if filename.suffix.lower() == ".json":
                # Same gate as opening a project: checksums, asset closure, baseline, FK, presentation.
                from urdf2dt.projects import prepare_project

                _folder, _data, _document, _app, overrides = prepare_project(filename)
                record["valid"] = True  # prepare_project raises on any failed check
                for key, values in overrides.items():
                    if values.get("path"):  # prepare_project already resolved this path
                        path = Path(values["path"])
                        record["assets"].append(
                            {"element": key, "resolved": str(path), "exists": path.is_file()}
                        )
                record["scope"] = "Project integrity, asset closure, baseline, edited FK and presentation"
                records.append(record)
                continue
            document = RobotDocument.load(filename)
            for i, serial_path in enumerate(document.paths):
                app = Application(document.select(i))
                report = validate_global_fk(
                    app.run.chain, app.run.automatic_model, app.run.config
                )
                record["paths"].append(
                    {"links": list(serial_path), "fk_passed": report.passed}
                )
            for link in document.root.findall("link"):
                for kind in ("visual", "collision"):
                    for node in link.findall(kind):
                        status = describe(node, Path(filename), None, {})
                        record["assets"].append(
                            {"link": link.get("name"), "layer": kind, **status}
                        )
            record["valid"] = all(p["fk_passed"] for p in record["paths"])
        except Exception as exc:
            record["error"] = str(exc)
        records.append(record)
    return {
        "schema_version": "1.0",
        "scope": "Independent serial paths; asset availability is separate from kinematic validity",
        "robots": records,
    }
