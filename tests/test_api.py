"""HTTP tests for urdf2dt_api (phase 5, step 2). Every endpoint is called through httpx's ASGI transport.

Values are checked against the core library called directly, so the API adds no physics of its own.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
import numpy as np
import pytest

from urdf2dt import open_robot
from urdf2dt_api.app import create_app

ROOT = Path(__file__).resolve().parents[1]
UR5 = ROOT / "robots/ur5/ur5_serial.urdf"
PANDA = ROOT / "robots/panda/panda_serial.urdf"


class Api:
    """Synchronous wrapper: each call runs one request on the same app (and so the same robots)."""

    def __init__(self, app):
        self.app = app

    def request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def run() -> httpx.Response:
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
                return await client.request(method, url, **kwargs)
        return asyncio.run(run())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self.request("POST", url, **kwargs)


@pytest.fixture()
def api():
    return Api(create_app())


@pytest.fixture()
def ur5_id(api):
    return api.post("/api/robots", json={"sample": "ur5"}).json()["id"]


@pytest.fixture()
def ur5():
    return open_robot(UR5)


Q0 = [0.3, -1.1, 0.8, -0.4, 0.9, 0.2]


def test_health(api):
    body = api.get("/api/health").json()
    assert body["status"] == "ok" and body["open_robots"] == 0


def test_samples_lists_the_industrial_arm(api):
    samples = api.get("/api/samples").json()["samples"]
    assert [s["id"] for s in samples] == ["ur5"]


def test_open_sample_reports_size_and_units(api, ur5):
    info = api.post("/api/robots", json={"sample": "ur5"})
    assert info.status_code == 200
    body = info.json()
    assert body["id"] == "r1"
    assert body["dof"] == ur5.dof == 6
    assert body["joint_names"] == list(ur5.joint_names)
    assert body["link_count"] == 9  # world, base, six joints' links and tool0 (fixed joints count)
    assert body["joint_limits"]["units"] == "rad or m per joint"
    assert len(body["joint_limits"]["lower"]) == 6


def test_open_by_absolute_path(api):
    body = api.post("/api/robots", json={"path": str(PANDA)}).json()
    assert body["dof"] == 7 and body["base_link"] == "world"


def test_several_leaves_open_at_the_suggested_tip_and_list_the_others(api):
    upstream = ROOT / "robots/ur5/ur5_upstream.urdf"
    opened = api.post("/api/robots", json={"path": str(upstream)})
    assert opened.status_code == 200
    body = opened.json()
    assert body["tip_link"] == body["tip_choices"][0] and len(body["tip_choices"]) > 1
    assert "tool0" in body["tip_choices"]
    other = next(t for t in body["tip_choices"] if t != body["tip_link"])
    chosen = api.post("/api/robots", json={"path": str(upstream), "tip": other})
    assert chosen.status_code in (200, 422)  # a chosen tip opens, or says why its chain cannot be used


def test_panda_opens_at_its_end_effector_not_a_finger(api):
    body = api.post("/api/robots", json={"path": str(ROOT / "robots/franka_panda/panda.urdf")}).json()
    assert body["tip_link"] == "end_effector_frame"
    assert "panda_leftfinger" in body["tip_choices"]


def test_open_rejects_bad_requests(api, tmp_path):
    assert api.post("/api/robots", json={}).status_code == 422
    assert api.post("/api/robots", json={"sample": "ur5", "path": str(UR5)}).status_code == 422
    assert api.post("/api/robots", json={"sample": "nope"}).status_code == 404
    assert api.post("/api/robots", json={"path": str(tmp_path / "gone.urdf")}).status_code == 404
    text = tmp_path / "notes.txt"
    text.write_text("x", encoding="utf-8")
    assert api.post("/api/robots", json={"path": str(text)}).status_code == 422
    assert api.post("/api/robots", json={"sample": "ur5", "extra": 1}).status_code == 422


def test_open_rejects_invalid_urdf(api, tmp_path):
    bad = tmp_path / "bad.urdf"
    bad.write_text("<robot name='x'><link name='a'/></robot>", encoding="utf-8")
    response = api.post("/api/robots", json={"path": str(bad), "base": "missing"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] in {"invalid_urdf", "invalid_input"}


def test_unknown_robot_is_404_everywhere(api):
    for method, url, body in [
        ("GET", "/api/robots/r9", None),
        ("GET", "/api/robots/r9/tree", None),
        ("GET", "/api/robots/r9/dh", None),
        ("POST", "/api/robots/r9/fk", {"q": Q0}),
        ("POST", "/api/robots/r9/jacobian", {"q": Q0}),
        ("POST", "/api/robots/r9/ik", {"target": np.eye(4).tolist()}),
        ("POST", "/api/robots/r9/manipulability", {"q": Q0}),
        ("POST", "/api/robots/r9/workspace", {"count": 10}),
        ("POST", "/api/robots/r9/dynamics", {"q": Q0}),
    ]:
        response = api.request(method, url, json=body)
        assert response.status_code == 404, url
        assert response.json()["error"]["code"] == "unknown_robot"


def test_tree_lists_joints_and_chain(api, ur5_id):
    body = api.get(f"/api/robots/{ur5_id}/tree").json()
    assert len(body["joints"]) >= 6
    assert body["chain"]["base"] == "world" and body["chain"]["tip"] == "tool0"
    assert len(body["chain"]["links"]) == 9
    assert body["units"]["xyz"] == "m"
    assert all(j["type"] in {"revolute", "continuous", "prismatic", "fixed"} for j in body["joints"])


def test_dh_table_default_four_decimals(api, ur5_id, ur5):
    body = api.get(f"/api/robots/{ur5_id}/dh").json()
    assert body["precision"] == 4 and len(body["rows"]) == 6
    row = body["rows"][0]
    assert row["a_m"] == pytest.approx(ur5.dh_table()[0].a, abs=0)
    assert row["display"]["d"] == f"{ur5.dh_table()[0].d:.4f}"
    assert body["units"] == {"a": "m", "d": "m", "alpha": "rad", "theta_offset": "rad"}


def test_dh_precision_is_chosen_and_checked(api, ur5_id):
    assert api.get(f"/api/robots/{ur5_id}/dh?precision=2").json()["rows"][0]["display"]["d"].count(".") == 1
    assert len(api.get(f"/api/robots/{ur5_id}/dh?precision=2").json()["rows"][0]["display"]["d"].split(".")[1]) == 2
    assert api.get(f"/api/robots/{ur5_id}/dh?precision=13").status_code == 422


def test_fk_matches_core(api, ur5_id, ur5):
    body = api.post(f"/api/robots/{ur5_id}/fk", json={"q": Q0}).json()
    T = np.asarray(body["matrix"])
    assert np.max(np.abs(T - ur5.fk(Q0))) < 1e-12
    assert np.max(np.abs(np.asarray(body["position_m"]) - T[:3, 3])) == 0
    assert len(body["rpy_rad"]) == 3


def test_fk_rejects_wrong_length(api, ur5_id):
    response = api.post(f"/api/robots/{ur5_id}/fk", json={"q": [0.0, 0.0]})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_input"


def test_jacobian_matches_core(api, ur5_id, ur5):
    body = api.post(f"/api/robots/{ur5_id}/jacobian", json={"q": Q0}).json()
    assert np.max(np.abs(np.asarray(body["matrix"]) - ur5.jacobian(Q0))) < 1e-12
    assert body["rows"][0] == "vx"


def test_ik_round_trip_and_unreachable(api, ur5_id, ur5):
    target = ur5.fk(Q0).tolist()
    seed = [q + 0.05 for q in Q0]
    body = api.post(f"/api/robots/{ur5_id}/ik", json={"target": target, "seed": seed}).json()
    assert body["status"] == "solved" and body["success"] is True
    best = np.asarray(body["solutions"][0])
    assert np.max(np.abs(ur5.fk(best) - ur5.fk(Q0))) < 1e-6
    assert body["distances"] == sorted(body["distances"])
    far = np.eye(4)
    far[0, 3] = 10.0
    unreachable = api.post(f"/api/robots/{ur5_id}/ik", json={"target": far.tolist()}).json()
    assert unreachable["status"] == "unreachable" and unreachable["solutions"] == []


def test_ik_rejects_bad_target(api, ur5_id):
    assert api.post(f"/api/robots/{ur5_id}/ik", json={"target": [[1.0, 0.0]]}).status_code == 422


def test_manipulability_matches_core(api, ur5_id, ur5):
    body = api.post(f"/api/robots/{ur5_id}/manipulability", json={"q": Q0}).json()
    expected = ur5.manipulability(Q0)
    assert body["yoshikawa"] == pytest.approx(expected.yoshikawa, rel=1e-12)
    assert body["singular"] is expected.singular


def test_workspace_returns_a_capped_cloud(api, ur5_id):
    body = api.post(f"/api/robots/{ur5_id}/workspace", json={"count": 500, "seed": 3, "max_points": 100}).json()
    assert len(body["manipulability_points"]) == len(body["points_m"]) == body["points_returned"]
    assert body["count"] == 500 and body["points_returned"] == 100
    assert len(body["points_m"]) == 100 and len(body["points_m"][0]) == 3
    assert 0.0 <= body["singular_fraction"] <= 1.0
    assert 0.5 < body["reach_m"] < 1.5  # UR5 reach is about 0.85 m plus the tool
    assert api.post(f"/api/robots/{ur5_id}/workspace", json={"count": 0}).status_code == 422


def test_dynamics_matches_core(api):
    """Panda has inertial data in its URDF, as does the UR5 sample (thesis values)."""
    panda = open_robot(PANDA)
    rid = api.post("/api/robots", json={"path": str(PANDA)}).json()["id"]
    q, qd, qdd = np.array([0.3, -0.6, 0.2, -1.8, 0.4, 1.4, 0.6]), np.full(7, 0.2), np.full(7, 0.1)
    tau = panda.inverse_dynamics(q, qd, qdd)
    body = api.post(f"/api/robots/{rid}/dynamics",
                    json={"q": q.tolist(), "qd": qd.tolist(), "qdd": qdd.tolist(), "tau": tau.tolist()}).json()
    assert np.max(np.abs(np.asarray(body["mass_matrix"]) - panda.mass_matrix(q))) < 1e-12
    assert np.max(np.abs(np.asarray(body["gravity_Nm"]) - panda.gravity(q))) < 1e-12
    assert np.max(np.abs(np.asarray(body["coriolis_Nm"]) - panda.coriolis(q, qd))) < 1e-12
    assert np.max(np.abs(np.asarray(body["inverse_dynamics_Nm"]) - tau)) < 1e-9
    assert np.max(np.abs(np.asarray(body["forward_dynamics"]) - qdd)) < 1e-6


def test_forward_dynamics_on_sample_with_thesis_inertia(api, ur5_id):
    response = api.post(f"/api/robots/{ur5_id}/dynamics", json={"q": Q0, "tau": [0.0] * 6})
    assert response.status_code == 200
    assert len(response.json()["forward_dynamics"]) == 6


def test_forward_dynamics_without_inertia_keeps_the_other_results_and_says_why(api):
    massless = ROOT / "robots/abb_crb15000_support/urdf/crb15000_5_95.urdf"  # no <inertial> anywhere
    rid = api.post("/api/robots", json={"path": str(massless)}).json()["id"]
    body = api.post(f"/api/robots/{rid}/dynamics", json={"q": [0.0] * 6, "tau": [0.0] * 6})
    assert body.status_code == 200
    result = body.json()
    assert "mass_matrix" in result and "forward_dynamics" not in result
    assert "no <inertial>" in result["forward_dynamics_error"]


def test_dynamics_defaults_and_length_check(api, ur5_id):
    body = api.post(f"/api/robots/{ur5_id}/dynamics", json={"q": Q0}).json()
    assert "forward_dynamics" not in body and "inverse_dynamics_Nm" not in body
    assert api.post(f"/api/robots/{ur5_id}/dynamics", json={"q": Q0, "qd": [1.0]}).status_code == 422


def test_project_save_then_open_restores_robot_and_pose(api, ur5_id, tmp_path):
    path = str(tmp_path / "arm.u2dt")
    saved = api.post("/api/projects/save", json={"robot_id": ur5_id, "path": path, "q": Q0}).json()
    assert saved["model_id"] >= 1 and saved["session_id"] >= 1
    reopened = api.post("/api/projects/open", json={"path": path, "session_id": saved["session_id"]})
    assert reopened.status_code == 200
    body = reopened.json()
    assert body["id"] != ur5_id and body["dof"] == 6
    assert body["q"] == Q0
    fk = api.post(f"/api/robots/{body['id']}/fk", json={"q": Q0}).json()["matrix"]
    original = api.post(f"/api/robots/{ur5_id}/fk", json={"q": Q0}).json()["matrix"]
    assert np.max(np.abs(np.asarray(fk) - np.asarray(original))) < 1e-12


def test_project_open_refuses_missing_file_and_unknown_session(api, ur5_id, tmp_path):
    missing = api.post("/api/projects/open", json={"path": str(tmp_path / "none.u2dt"), "session_id": 1})
    assert missing.status_code == 404
    path = str(tmp_path / "p.u2dt")
    api.post("/api/projects/save", json={"robot_id": ur5_id, "path": path})
    response = api.post("/api/projects/open", json={"path": path, "session_id": 99})
    assert response.status_code == 404 and response.json()["error"]["code"] == "unknown_session"


def test_file_check_keeps_existing_only(api, tmp_path):
    present = tmp_path / "here.urdf"
    present.write_text("<robot name='x'/>", encoding="utf-8")
    gone = str(tmp_path / "gone.urdf")
    body = api.post("/api/files/check", json={"paths": [str(present), gone]}).json()
    assert body == {"existing": [str(present)], "missing": [gone]}


def test_frames_match_core_for_links_and_dh(api):
    panda = open_robot(PANDA)
    rid = api.post("/api/robots", json={"path": str(PANDA)}).json()["id"]
    q = [0.2, -0.5, 0.1, -1.6, 0.3, 1.2, 0.4]
    body = api.post(f"/api/robots/{rid}/frames", json={"q": q}).json()
    assert len(body["links"]) == len(panda.chain.joints) + 1
    assert len(body["dh"]) == panda.dof + 1
    assert np.max(np.abs(np.asarray(body["links"][-1]["matrix"]) - panda.fk_urdf(q))) < 1e-9
    assert np.max(np.abs(np.asarray(body["dh"][0]["matrix"]) - panda.model.base_transform)) < 1e-12
    assert api.post(f"/api/robots/{rid}/frames", json={"q": [0.0]}).status_code == 422


def test_visuals_list_meshes_with_urls(api):
    rid = api.post("/api/robots", json={"path": str(PANDA)}).json()["id"]
    body = api.get(f"/api/robots/{rid}/visuals").json()
    meshes = [v for v in body["visuals"] if v["kind"] == "mesh"]
    assert meshes and meshes[0]["url"] == f"/api/robots/{rid}/meshes/0"
    assert all(v["kind"] in {"mesh", "box", "cylinder", "sphere", "unsupported"} for v in body["visuals"])


def test_mesh_endpoint_serves_a_readable_stl(api):
    from urdf2dt_api.meshes import read_stl

    rid = api.post("/api/robots", json={"path": str(PANDA)}).json()["id"]
    response = api.get(f"/api/robots/{rid}/meshes/0")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("model/stl")
    assert len(read_stl(response.content)) > 0
    assert api.get(f"/api/robots/{rid}/meshes/999").status_code == 404


def test_web_ui_is_served_at_root_when_built(tmp_path):
    (tmp_path / "index.html").write_text("<!doctype html><title>URDF2DT</title>", encoding="utf-8")
    app = create_app(tmp_path)
    page = Api(app).get("/")
    assert page.status_code == 200 and "URDF2DT" in page.text
    assert page.headers["cache-control"] == "no-cache"  # an updated app must not show the old page
    assert Api(app).get("/api/health").json()["status"] == "ok"


def test_no_web_ui_without_a_build(api):
    assert api.get("/").status_code == 404


def _mesh_robot(tmp_path, name: str, text: str):
    (tmp_path / "meshes").mkdir(parents=True, exist_ok=True)
    (tmp_path / "meshes" / name).write_bytes(text.encode("utf-8"))
    urdf = tmp_path / "robot.urdf"
    urdf.write_text(
        '<robot name="m"><link name="base"/>'
        f'<link name="arm"><visual><geometry><mesh filename="meshes/{name}"/></geometry></visual></link>'
        '<joint name="j" type="revolute"><parent link="base"/><child link="arm"/><axis xyz="0 0 1"/>'
        '<limit lower="-1" upper="1" effort="1" velocity="1"/></joint></robot>',
        encoding="utf-8",
    )
    return urdf


def test_obj_and_dae_meshes_are_served_as_they_are(api, tmp_path):
    obj = "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n"
    urdf = _mesh_robot(tmp_path, "part.obj", obj)
    rid = api.post("/api/robots", json={"path": str(urdf)}).json()["id"]
    visual = next(v for v in api.get(f"/api/robots/{rid}/visuals").json()["visuals"] if v["kind"] == "mesh")
    assert visual["format"] == "obj"
    response = api.get(visual["url"])
    assert response.status_code == 200 and response.text == obj
    assert response.headers["X-Simplified"] == "false"

    urdf = _mesh_robot(tmp_path / "dae", "part.dae", "<COLLADA/>")
    rid = api.post("/api/robots", json={"path": str(urdf)}).json()["id"]
    visual = next(v for v in api.get(f"/api/robots/{rid}/visuals").json()["visuals"] if v["kind"] == "mesh")
    assert visual["format"] == "dae"
    assert api.get(visual["url"]).headers["content-type"].startswith("model/vnd.collada+xml")


def test_report_is_returned_and_stored_in_the_project(api, ur5_id, tmp_path):
    import base64

    from urdf2dt.storage.store import ProjectStore

    project = tmp_path / "reports.sqlite"
    body = api.post(f"/api/robots/{ur5_id}/reports", json={"format": "pdf", "project": str(project)}).json()
    assert body["filename"].endswith("-report.pdf") and len(body["content_sha256"]) == 64
    pdf = base64.b64decode(body["content_base64"])
    assert pdf.startswith(b"%PDF-")
    with ProjectStore(project) as store:
        assert store.report(body["report_id"]) == ("pdf", pdf)
    html = api.post(f"/api/robots/{ur5_id}/reports",
                    json={"format": "html", "project": str(project), "q": [0.1, 0, 0, 0, 0, 0], "angle_unit": "deg"}).json()
    assert base64.b64decode(html["content_base64"]).startswith(b"<!DOCTYPE html>")
    assert api.post(f"/api/robots/{ur5_id}/reports", json={"format": "docx", "project": str(project)}).status_code == 422
    assert api.post(f"/api/robots/{ur5_id}/reports",
                    json={"format": "html", "project": str(tmp_path / "no" / "x.sqlite")}).status_code == 422
    junk = tmp_path / "junk.sqlite"
    junk.write_bytes(b"not a database " * 64)
    assert api.post(f"/api/robots/{ur5_id}/reports", json={"format": "html", "project": str(junk)}).status_code == 422
