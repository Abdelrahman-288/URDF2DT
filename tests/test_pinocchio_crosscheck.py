"""External cross-check against Pinocchio (plan 4f.3) for UR5, SCARA and Panda (serial).

The whole module is skipped when ``pinocchio`` is not importable. On the development machine
(Windows, Python 3.12) it is not installable: ``pin`` 3.4.0 failed to build from source and
``pin`` 3.7.0 has no Windows wheel. So these tests have NOT been run. They are written against
the Pinocchio 3 API (with 2.x fallbacks) and need a run on a machine where ``pin`` installs.

Tolerance: 1e-9 absolute on every entry of the tool pose and of the 6 x n Jacobian. Pinocchio
has no fixed 'tool' frame, so the tip is the URDF link frame of ``chain.tip_link``, which is the
same point fk_urdf uses.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

pin = pytest.importorskip("pinocchio")

import urdf2dt  # noqa: E402  (import after the skip check)

ROOT = Path(__file__).resolve().parents[1]
ROBOTS = {
    "ur5": ROOT / "robots/ur5/ur5_serial.urdf",
    "scara": ROOT / "robots/scara/scara_rrpr.urdf",
    "panda_serial": ROOT / "robots/panda/panda_serial.urdf",
}
TOLERANCE = 1e-9
REFERENCE = getattr(pin, "ReferenceFrame", pin).LOCAL_WORLD_ALIGNED
pytestmark = pytest.mark.benchmark



def _pinocchio_configuration(model, names, q) -> np.ndarray:
    """Map our q (one value per DH coordinate, by joint name) to Pinocchio's configuration.

    Unbounded revolute joints (URDF "continuous") use (cos, sin) in Pinocchio, so nq can exceed dof.
    """
    configuration = np.array(pin.neutral(model), dtype=float)
    for name, value in zip(names, q):
        joint = model.joints[model.getJointId(name)]
        if joint.nq == 2:
            configuration[joint.idx_q:joint.idx_q + 2] = (np.cos(value), np.sin(value))
        else:
            configuration[joint.idx_q] = value
    return configuration


@pytest.mark.parametrize("name", sorted(ROBOTS))
def test_fk_and_jacobian_match_pinocchio(name: str) -> None:
    robot = urdf2dt.open_robot(ROBOTS[name])
    model = pin.buildModelFromUrdf(str(ROBOTS[name]))
    data = model.createData()
    frame_id = model.getFrameId(robot.chain.tip_link)
    rng = np.random.default_rng(42)
    lower, upper = robot.joint_limits
    low = np.where(np.isfinite(lower), lower, -np.pi)
    high = np.where(np.isfinite(upper), upper, np.pi)
    for q in rng.uniform(low, high, size=(10, robot.dof)):
        configuration = _pinocchio_configuration(model, robot.joint_names, q)
        pin.forwardKinematics(model, data, configuration)
        pin.updateFramePlacements(model, data)
        expected_pose = np.array(data.oMf[frame_id].homogeneous, dtype=float)
        assert np.allclose(robot.fk_urdf(q), expected_pose, rtol=0.0, atol=TOLERANCE), name
        pin.computeFrameJacobian(model, data, configuration, frame_id, REFERENCE)
        expected_jacobian = np.array(pin.getFrameJacobian(model, data, frame_id, REFERENCE), dtype=float)
        assert np.allclose(robot.jacobian(q), expected_jacobian, rtol=0.0, atol=TOLERANCE), name
