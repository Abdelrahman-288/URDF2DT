"""Reproducible reports (phase 6): same inputs give the same content; the bytes are kept in SQLite."""

from __future__ import annotations

import base64
import re
from pathlib import Path

import numpy as np
import pytest
from urdf2dt.version import APP_VERSION

from urdf2dt import open_robot
from urdf2dt.reports import build_content, current_versions, render_html, render_pdf, save_report
from urdf2dt.storage.store import ProjectStore

ROOT = Path(__file__).resolve().parents[1]
UR5 = ROOT / "robots/ur5/ur5_serial.urdf"
Q = [0.1, -0.5, 0.8, 0.0, 0.3, 0.0]
GENERATED = "2026-12-20T10:00:00Z"


@pytest.fixture(scope="module")
def robot():
    return open_robot(UR5)


def _versions():
    return current_versions()


def test_same_inputs_give_identical_content_and_pdf(robot):
    first = build_content(robot, Q, versions=_versions())
    second = build_content(robot, Q, versions=_versions())
    assert first == second and first.digest == second.digest
    assert render_pdf(first, GENERATED) == render_pdf(second, GENERATED)


def test_only_the_timestamp_differs_between_two_runs(robot):
    content = build_content(robot, Q, versions=_versions())
    one = render_html(content, "2026-12-20T10:00:00Z")
    two = render_html(content, "2026-12-21T08:30:00Z")
    strip = lambda text: re.sub(r"Generated \S+", "Generated <time>", text)  # noqa: E731
    assert one != two
    assert strip(one) == strip(two)


def test_a_changed_input_changes_the_content(robot):
    base = build_content(robot, Q, versions=_versions())
    moved = build_content(robot, [0.2, -0.5, 0.8, 0.0, 0.3, 0.0], versions=_versions())
    assert base.digest != moved.digest


def test_content_records_inputs_versions_and_results(robot):
    content = build_content(robot, Q, versions=_versions())
    titles = [s.title for s in content.sections]
    assert titles == ["Inputs", "Versions", "Kinematic model", "Forward kinematics",
                      "Jacobian and manipulability", "Dynamics at this pose", "Validation"]
    html = render_html(content, GENERATED)
    assert "URDF content SHA-256" in html and "Degrees of freedom" in html
    assert "numpy" in html and "Python" in html and APP_VERSION in html
    tool = robot.fk(Q)
    assert f"{tool[0, 3]:.4f}" in html  # tool x, four decimals (the default)
    dh = next(t for s in content.sections for t in s.tables if t.title == "Standard DH table")
    assert len(dh.rows) == 6
    jac = next(t for s in content.sections for t in s.tables if t.title.startswith("Jacobian ("))
    assert len(jac.rows) == 6


def test_validation_reports_the_missing_inertia_of_the_sample(robot):
    # robots/ur5/ur5_serial.urdf carries thesis inertials (phase 3), so the mass matrix is no longer zero.
    content = build_content(robot, Q, versions=_versions())
    validation = content.sections[-1]
    assert dict(validation.items)["Status"] == "passed with warnings"
    # Only the massless tool0 frame is noted: the six arm links have inertia, and base_link is fixed
    # to the world before the first joint, so its mass never enters the dynamics.
    assert len(validation.notes) == 1
    assert "inertial_missing" in validation.notes[0] and "tool0" in validation.notes[0]


def test_degrees_and_precision_are_chosen(robot):
    text = render_html(build_content(robot, Q, precision=2, angle_unit="deg", versions=_versions()), GENERATED)
    assert "alpha (deg)" in text
    assert "-90.00" in text  # alpha of the UR5 shoulder row is -pi/2
    with pytest.raises(ValueError):
        build_content(robot, Q, precision=13)
    with pytest.raises(ValueError):
        build_content(robot, Q, angle_unit="grad")
    with pytest.raises(ValueError):
        build_content(robot, Q[:3])


def test_pdf_is_a_pdf_and_has_the_title(robot):
    data = render_pdf(build_content(robot, Q, versions=_versions()), GENERATED)
    assert data.startswith(b"%PDF-")
    assert b"/Title" in data and b"/Producer" in data


def test_saved_report_reads_back_and_robot_is_reused(robot, tmp_path):
    content = build_content(robot, Q, versions=_versions())
    html = render_html(content, GENERATED).encode("utf-8")
    pdf = render_pdf(content, GENERATED)
    path = tmp_path / "project.sqlite"
    with ProjectStore(path) as store:
        html_id = save_report(store, robot, "html", html)
        pdf_id = save_report(store, robot, "pdf", pdf)
        assert store.report(html_id) == ("html", html)
        assert store.report(pdf_id) == ("pdf", pdf)
        assert len(store.robots()) == 1  # the second report reuses the robot and its model
    with pytest.raises(ValueError):
        with ProjectStore(path) as store:
            save_report(store, robot, "docx", b"x")
