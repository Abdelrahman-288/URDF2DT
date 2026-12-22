"""Linked joints, xacro, repairs, mass estimates, collision, motion, planning, simulation, balance, vehicles."""

import numpy as np
import pytest

import urdf2dt
from urdf2dt.analysis.balance import balance
from urdf2dt.analysis.collision import CollisionChecker
from urdf2dt.dynamics.estimate import DENSITY, estimate
from urdf2dt.dynamics.simulate import simulate
from urdf2dt.model.tree import URDFTreeError
from urdf2dt.motion import limits_for, plan, trajectory
from urdf2dt.parser.urdf_input import URDFInput, URDFInputError
from urdf2dt.parser.xacro_expand import check_expression, expand_xacro
from urdf2dt.shapes import Shape
from urdf2dt.vehicles import run_vehicle


def urdf(body: str, name: str = 'name="r"') -> URDFInput:
    return URDFInput("r.urdf", f"<robot {name}>{body}</robot>".encode())


def link(name: str, size: str = "0.4 0.05 0.05", at: str = "0.2 0 0", mass: bool = True) -> str:
    inertial = (f'<inertial><origin xyz="{at}"/><mass value="1"/><inertia ixx="0.01" iyy="0.02" izz="0.02" ixy="0" ixz="0" iyz="0"/></inertial>'
                if mass else "")
    return f'<link name="{name}">{inertial}<collision><origin xyz="{at}"/><geometry><box size="{size}"/></geometry></collision></link>'


def joint(name: str, parent: str, child: str, xyz: str = "0.4 0 0", axis: str = "0 0 1", kind: str = "revolute",
          limit: str = 'lower="-3" upper="3" velocity="2" effort="50"', extra: str = "") -> str:
    return (f'<joint name="{name}" type="{kind}"><origin xyz="{xyz}"/><parent link="{parent}"/><child link="{child}"/>'
            f'<axis xyz="{axis}"/><limit {limit}/>{extra}</joint>')


ARM = link("a", "0.1 0.1 0.1", "0 0 0") + link("b") + link("c") + link("d") + joint("j1", "a", "b", "0 0 0") + joint("j2", "b", "c") + joint("j3", "c", "d")
LINKED = ARM.replace("</joint>", '<mimic joint="j2" multiplier="-0.5" offset="0.1"/></joint>').replace(
    '<mimic joint="j2" multiplier="-0.5" offset="0.1"/></joint>', "</joint>", 2)  # only j3 follows


def test_linked_joints_have_one_value_and_consistent_results():
    robot = urdf2dt.open_robot(urdf(LINKED))
    assert robot.joint_names == ("j1", "j2") and len(robot.dh_table()) == 3
    q, h = np.array([0.3, -0.7]), 1e-6
    assert robot.row_values(q) == pytest.approx([0.3, -0.7, 0.45])
    assert np.allclose(robot.fk(q), robot.fk_urdf(q), atol=1e-12)
    J = robot.jacobian(q)
    for i in range(2):
        step = np.eye(2)[i] * h
        assert np.allclose((robot.fk(q + step)[:3, 3] - robot.fk(q - step)[:3, 3]) / (2 * h), J[:3, i], atol=1e-8)
    qd, qdd = np.array([0.4, -1.1]), np.array([0.2, 0.9])
    assert np.allclose(robot.forward_dynamics(q, qd, robot.inverse_dynamics(q, qd, qdd)), qdd)
    reached = robot.ik(robot.fk(q), seed=[0.2, -0.6])
    assert reached.success and np.allclose(robot.fk(reached.solutions[0]), robot.fk(q), atol=1e-7)
    assert robot.sample_workspace(50).joints.shape == (50, 2)


def test_every_link_has_a_pose_that_agrees_with_the_chain():
    robot = urdf2dt.open_robot(urdf(LINKED + link("side") + joint("s", "b", "side", "0 0.2 0")), tip="d")
    poses = robot.tree_pose().links([0.3, -0.7])
    assert set(poses) == {"a", "b", "c", "d", "side"}
    assert np.allclose(poses["d"], robot.link_frames([0.3, -0.7])[-1])


def test_repairs_are_made_only_when_asked_and_are_listed():
    broken = urdf(ARM.replace('lower="-3" upper="3"', 'lower="3" upper="-3"', 1).replace('axis xyz="0 0 1"', 'axis xyz="0 0 0"', 1)
                  .replace(link("d"), "") + "<gazebo:thing/>", name="")
    with pytest.raises(URDFTreeError):
        urdf2dt.open_robot(broken)
    robot = urdf2dt.open_robot(broken, repair=True)
    notes = " ".join(w.message for w in robot.warnings if w.code == "repaired")
    assert robot.name == "r" and robot.dof == 3
    for part in ("no name", "swapped", "axis", "missing link 'd'", "prefixes"):
        assert part in notes


def test_xacro_expands_and_refuses_to_run_code(tmp_path):
    good = tmp_path / "arm.urdf.xacro"
    good.write_text('<robot name="x" xmlns:xacro="http://www.ros.org/wiki/xacro"><xacro:property name="n" value="${2*0.2}"/>'
                    '<xacro:macro name="l" params="name"><link name="${name}"/></xacro:macro><xacro:l name="a"/><xacro:l name="b"/>'
                    '<joint name="j" type="continuous"><origin xyz="${n} 0 0"/><parent link="a"/><child link="b"/></joint></robot>')
    robot = urdf2dt.open_robot(good)
    assert robot.dof == 1 and robot.fk([0.0])[0, 3] == pytest.approx(0.4)
    for expression in ("().__class__", "[x for x in ().__class__.__bases__]", "(lambda: 0).__globals__", "'{0.__class__}'.format(1)",
                       "(i for i in [1]).gi_frame"):
        with pytest.raises(ValueError):
            check_expression(expression)
        bad = tmp_path / "bad.xacro"
        bad.write_text(good.read_text().replace("${2*0.2}", "${" + expression + "}").replace("${n}", "${len(str(n))}"))
        with pytest.raises(URDFInputError):
            expand_xacro(bad)
    bad.write_text(good.read_text().replace("${2*0.2}", "$(env PATH)").replace("${n}", "${len(str(n))}"))
    with pytest.raises(URDFInputError):
        expand_xacro(bad)


def test_mass_estimate_of_a_box_is_exact_for_its_density():
    size = np.array([0.4, 0.2, 0.1])
    corners = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * size + [1, 2, 3]
    value = estimate([Shape("l", corners)], density=1000.0)
    assert value.mass == pytest.approx(8.0) and value.com == pytest.approx((1, 2, 3))
    assert np.allclose(value.inertia_matrix(), np.diag([8 / 12 * (0.2**2 + 0.1**2), 8 / 12 * (0.4**2 + 0.1**2), 8 / 12 * (0.4**2 + 0.2**2)]))
    robot = urdf2dt.open_robot(urdf(ARM.replace(link("d"), link("d", mass=False))), estimate_mass=True)
    assert [w.element for w in robot.warnings if w.code == "inertia_estimated"] == ["d"]
    assert robot.tree.inertia_of("d").mass == pytest.approx(0.4 * 0.05 * 0.05 * DENSITY)


def checker(robot, floor=None):
    pytest.importorskip("mujoco")
    return CollisionChecker(robot.tree, robot.tree_pose(), floor)


def test_collision_with_itself_and_the_floor():
    robot = urdf2dt.open_robot(urdf(ARM))
    check = checker(robot)
    assert check.free([0.0, 0.0, 0.0])
    folded = check.near([0.0, 2.6, 2.6])  # the last link comes back across the first
    assert {(c.a, c.b) for c in folded} >= {("b", "d")} and folded[0].distance_m < 0
    gap = checker(robot).near([0.0, 0.0, 0.0], margin=0.5)  # b and d: 0.4 m apart along the straight arm
    assert next(c.distance_m for c in gap if (c.a, c.b) == ("b", "d")) == pytest.approx(0.4, abs=1e-6)
    down = urdf2dt.open_robot(urdf(ARM.replace('axis xyz="0 0 1"', 'axis xyz="0 1 0"')))
    assert [c.b for c in checker(down, floor=-0.1).near([0.5, 0.0, 0.0])] == ["floor"] * 3


def test_planned_motion_goes_round_the_collision():
    robot = urdf2dt.open_robot(urdf(ARM))
    free = checker(robot).free
    start, goal = np.array([0.0, 2.2, 1.0]), np.array([0.0, -2.2, -1.0])
    wall = lambda q: free(q) and not (abs(q[1]) < 0.3 and abs(q[2]) < 1.5)  # noqa: E731
    way = plan(start, goal, *robot.joint_limits, wall)
    assert way is not None and len(way) > 2
    path = trajectory(way, *limits_for(robot))
    assert np.allclose(path.q[0], start) and np.allclose(path.q[-1], goal)
    with pytest.raises(ValueError, match="start"):
        plan([0, 0, 0], goal, *robot.joint_limits, wall)


def test_trajectory_keeps_the_limits_and_its_rates_agree():
    robot = urdf2dt.open_robot(urdf(ARM))
    fastest, acceleration = limits_for(robot, 0.5)
    assert np.allclose(fastest, 1.0)  # half of the 2 rad/s in the file
    path = trajectory([[0, 0, 0], [1, -2, 0.1], [1, 1, 1]], fastest, acceleration, rate=400)
    assert np.all(np.abs(path.qd) <= fastest + 1e-9) and np.all(np.abs(path.qdd) <= acceleration + 1e-9)
    assert np.allclose(np.gradient(path.q, path.t, axis=0)[5:-5], path.qd[5:-5], atol=0.01)
    with pytest.raises(ValueError):
        trajectory([[0, 0, 0], [0, 0, 0]], fastest, acceleration)


def test_simulation_keeps_energy_holds_a_pose_and_respects_stops():
    swing = urdf2dt.open_robot(urdf(ARM.replace('axis xyz="0 0 1"', 'axis xyz="0 1 0"').replace('lower="-3" upper="3"', 'lower="-30" upper="30"')))
    start = [0.4, 0.3, -0.2]

    def height(q):
        frames = swing.link_frames(q)
        return sum((T @ [0.2, 0, 0, 1])[2] for T in frames[1:])  # 1 kg each

    run = simulate(swing, start, seconds=1.0, step=0.0025)
    energy = run.kinetic + 9.81 * np.array([height(q) for q in run.q])
    assert run.kinetic.max() > 1 and np.ptp(energy) < 1e-3 * run.kinetic.max()
    held = simulate(swing, start, mode="hold", target=[0, 0, 0], seconds=3.0)
    assert np.abs(held.q[-1]).max() < 1e-3
    stops = urdf2dt.open_robot(urdf(ARM.replace('axis xyz="0 0 1"', 'axis xyz="0 1 0"').replace('lower="-3" upper="3"', 'lower="-0.2" upper="0.2"')))
    fallen = simulate(stops, [0, 0, 0], seconds=2.0)
    assert np.abs(fallen.q).max() <= 0.2 and fallen.stopped is None


def test_balance_depends_on_where_the_weight_is():
    foot = link("foot", "0.3 0.3 0.05", "0 0 0")
    robot = urdf2dt.open_robot(urdf(foot + link("body", "0.8 0.05 0.05", "0.4 0 0") + joint("j", "foot", "body", "0 0 0.5", "0 1 0")))
    assert balance(robot, [-np.pi / 2]).margin_m == pytest.approx(0.15, abs=1e-6)  # body straight up
    out = balance(robot, [0.0])  # 1 kg at 0.4 m, 1 kg at 0: centre 0.2 m, edge 0.15 m
    assert out.margin_m == pytest.approx(-0.05, abs=1e-6) and out.support_links == ("foot",)


def test_vehicles_match_their_closed_forms():
    circle = run_vehicle("wheeled", {"left": 4, "right": 6}, 3.0)  # 0.5 m/s, 0.5 rad/s: radius 1
    assert np.allclose(np.hypot(np.array(circle["path_m"])[:, 0], np.array(circle["path_m"])[:, 1] - 1), 1)
    drone = run_vehicle("drone", {}, 10.0)
    assert np.allclose(drone["path_m"][-1], [1, 0.5, 1.5], atol=0.02)
    speed = run_vehicle("underwater", {}, 60.0)["series"]["forward speed (m/s)"][-1]
    assert speed == pytest.approx(np.sqrt(20 / (0.5 * 1000 * 0.12)), rel=1e-3)
    with pytest.raises(ValueError):
        run_vehicle("drone", {"mass": -1})
