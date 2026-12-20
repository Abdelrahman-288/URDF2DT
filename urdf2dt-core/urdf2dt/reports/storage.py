"""Keep a rendered report in a SQLite project file (plan 4f: every report is stored)."""

from __future__ import annotations

from hashlib import sha256

from urdf2dt.api import Robot
from urdf2dt.storage.store import ProjectStore


def save_report(store: ProjectStore, robot: Robot, report_format: str, content: bytes) -> int:
    """Store the report bytes under the robot's source model; returns the report id.

    The robot and its source model are reused when the same name and URDF bytes are already stored,
    so a second report of the same robot does not add a second copy of the robot.
    """
    if report_format not in {"html", "pdf"}:
        raise ValueError("report format must be 'html' or 'pdf'")
    source = robot.tree.source.content
    digest = sha256(source).hexdigest()
    model_id: int | None = None
    for robot_id, name in store.robots():
        if name != robot.name:
            continue
        for model in store.model_versions(robot_id):
            if model.kind == "source" and model.sha256 == digest:
                model_id = model.id
                break
        if model_id is not None:
            break
    if model_id is None:
        model_id = store.add_model(store.add_robot(robot.name), "source", source)
    return store.add_report(model_id, report_format, content)
