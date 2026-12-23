"""Routes for checks, motion, simulation, exports, repairs, projects and notes."""

import base64
import json
from pathlib import Path

import pytest
from urdf2dt.version import APP_VERSION

pytest.importorskip("fastapi")
pytest.importorskip("mujoco")
from fastapi.testclient import TestClient  # noqa: E402

from tests.test_robot_features import ARM, link  # noqa: E402
from urdf2dt_api.app import create_app  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client():
    return TestClient(create_app())


def opened(client, folder, body=ARM, name='name="arm"', **options):
    path = folder / "arm.urdf"
    path.write_text(f"<robot {name}>{body}</robot>", encoding="utf-8")
    return client.post("/api/robots", json={"path": str(path), **options})


def test_repairs_are_offered_then_made(client, tmp_path):
    refused = opened(client, tmp_path, name="")
    assert refused.status_code == 422 and "no name" in refused.json()["error"]["repairs"][0]
    fixed = opened(client, tmp_path, name="", repair=True)
    assert fixed.status_code == 200 and fixed.json()["warnings"][0]["code"] == "repaired"
    hopeless = opened(client, tmp_path, body=link("a") + link("a"))
    assert hopeless.status_code == 422 and "repairs" not in hopeless.json()["error"]


def test_checks_motion_simulation_and_balance(client, tmp_path):
    rid = opened(client, tmp_path).json()["id"]
    bad = client.post(f"/api/robots/{rid}/check", json={"q": [3.0, 2.6, 2.6], "floor_m": None}).json()
    assert bad["near_limits"][0]["joint"] == "j1" and bad["contacts"][0]["touching"]
    move = client.post(f"/api/robots/{rid}/motion", json={"poses": [[0, 0, 0], [1, 0.5, 0]]}).json()
    assert move["q"][-1] == pytest.approx([1, 0.5, 0]) and move["collisions"] == [] and len(move["tau"]) == len(move["t"])
    assert client.post(f"/api/robots/{rid}/motion", json={"poses": [[0, 0, 0], [9, 0, 0]]}).status_code == 422
    run = client.post(f"/api/robots/{rid}/simulate", json={"q": [0, 0, 0], "mode": "hold", "target": [0.3, 0, 0], "seconds": 2}).json()
    assert run["q"][-1][0] == pytest.approx(0.3, abs=0.01)
    assert client.post(f"/api/robots/{rid}/balance", json={"q": [0, 0, 0]}).json()["mass_kg"] == pytest.approx(4)
    drag = client.post(f"/api/robots/{rid}/ik", json={"target": [[1, 0, 0, 50], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
                                                     "seed": [0.1, 0.1, 0.1], "position_only": True, "follow": True}).json()
    assert not drag["success"] and len(drag["closest"]) == 3


def test_estimated_masses_are_marked(client, tmp_path):
    body = ARM.replace(link("d"), link("d", mass=False))
    assert opened(client, tmp_path, body).json()["mass_estimated"] is False
    assert opened(client, tmp_path, body, estimate_mass=True).json()["mass_estimated"] is True


def test_exports_open_in_their_tools(client, tmp_path):
    import mujoco

    rid = opened(client, tmp_path).json()["id"]
    files = {k: client.post(f"/api/robots/{rid}/export", json={"kind": k}).json() for k in ("mujoco", "matlab", "python", "csv", "urdf")}
    text = {k: base64.b64decode(v["content_base64"]).decode() for k, v in files.items()}
    assert mujoco.MjModel.from_xml_string(text["mujoco"]).nv == 3
    assert text["csv"].count("\n") == 4 and "<robot" in text["urdf"]
    compile(text["python"], "x.py", "exec")
    assert files["matlab"]["filename"] == "arm_dh.m" and text["matlab"].count("Revolute(") == 3


def test_projects_notes_and_old_projects(client, tmp_path):
    from tests.test_project_library import build_legacy_project

    library = str(tmp_path / "p.sqlite")
    rid = opened(client, tmp_path).json()["id"]
    saved = client.post("/api/projects/save", json={"robot_id": rid, "path": library, "q": [0.1, 0, 0], "name": "mine"}).json()
    listing = client.post("/api/projects/notes", json={"path": library, "session_id": saved["session_id"], "author": "A", "body": "look"}).json()
    note = listing["sessions"][0]["notes"][0]
    assert note["body"] == "look" and not note["resolved"]
    assert client.post("/api/projects/notes/resolve", json={"path": library, "note_id": note["id"], "resolved": True}).json()["sessions"][0]["notes"][0]["resolved"]
    assert client.post("/api/projects/open", json={"path": library, "session_id": saved["session_id"]}).json()["q"] == [0.1, 0, 0]
    build_legacy_project(tmp_path / "old")
    brought = client.post("/api/projects/import", json={"path": library, "source": str(tmp_path / "old" / "project.json")}).json()
    assert brought["sessions"][0]["old_app"]
    assert client.post("/api/projects/open", json={"path": library, "session_id": brought["session_id"]}).json()["dof"] == 6
    (tmp_path / "junk.sqlite").write_text("not a database, but long enough to look at")
    assert client.post("/api/projects/list", json={"path": str(tmp_path / "junk.sqlite")}).status_code == 422
    json.dumps(brought)


def test_obstacles_paths_payload_summary_and_edits(client, tmp_path):
    rid = opened(client, tmp_path).json()["id"]
    post = {"name": "post", "kind": "cylinder", "size_m": [0.05, 1], "xyz_m": [0.9, 0, 0]}
    hit = client.post(f"/api/robots/{rid}/check", json={"q": [0, 0, 0], "obstacles": [post]}).json()
    assert [(c["a"], c["b"]) for c in hit["contacts"]] == [("d", "post")]
    assert client.post(f"/api/robots/{rid}/check", json={"q": [0, 0, 0], "obstacles": [post, post]}).status_code == 422
    ask = {"poses": [[0.5, 0, 0], [-0.5, 0, 0]], "obstacles": [post]}
    assert client.post(f"/api/robots/{rid}/motion", json=ask).json()["collisions"][0]["b"] == "post"
    for path in ("stop", "smooth"):
        round_it = client.post(f"/api/robots/{rid}/motion", json={**ask, "avoid": True, "path": path}).json()
        assert round_it["collisions"] == [] and len(round_it["waypoints"]) > 2
    past = client.post(f"/api/robots/{rid}/motion", json={"path": "smooth", "poses": [[0, 0, 0], [2.99, 0, 0], [2.5, 1, 0]]}).json()
    assert max(q[0] for q in past["q"]) <= 3 and "stops at each pose" in past["note"]
    line = {"path": "line", "poses": [[0.3, 0.8, 0.5], [0.6, 1.0, 0.2]]}
    slow, quick = (client.post(f"/api/robots/{rid}/motion", json={**line, "turn_acceleration": a}).json()["duration_s"] for a in (0.5, 5))
    assert slow > quick
    assert client.post(f"/api/robots/{rid}/motion", json={**line, "avoid": True}).status_code == 422
    load = client.post(f"/api/robots/{rid}/payload", json={"q": [0, 0, 0], "mass_kg": 2}).json()
    assert load["joints"][0]["limit"] == 50 and load["max_here_kg"] is None  # this arm moves flat: gravity never loads it
    changed = opened(client, tmp_path, edits=[{"element": "j2", "field": "x", "value": 0.6}]).json()
    assert changed["warnings"][0]["code"] == "edited"
    reach = [client.get(f"/api/robots/{i}/summary").json()["reach_m"] for i in (rid, changed["id"])]
    assert reach[1] - reach[0] == pytest.approx(0.2, abs=0.01)
    tree = client.get(f"/api/robots/{changed['id']}/tree").json()
    assert tree["mass_kg"]["b"] == 1 and tree["joints"][1]["effort"] == 50 and tree["joints"][1]["xyz_m"][0] == 0.6


def test_update_check_compares_versions_and_survives_being_offline(client, monkeypatch):
    import io
    import urllib.request

    asked = []

    def answer(tag):
        return lambda request, timeout, context: (asked.append(request), io.BytesIO(json.dumps({"tag_name": tag}).encode()))[1]

    for tag, newer in (("v99.0.0", True), ("v1.10.0", True), ("v0.9.9", False), (f"v{APP_VERSION}", False)):
        monkeypatch.setattr(urllib.request, "urlopen", answer(tag))
        assert client.post("/api/update/check").json()["newer"] is newer
    assert {r.get_header("User-agent") for r in asked} == {"URDF2DT"}  # nothing about the person or the robot

    def offline(*_args, **_kwargs):
        raise OSError("no network")

    monkeypatch.setattr(urllib.request, "urlopen", offline)
    assert client.post("/api/update/check").status_code == 503
