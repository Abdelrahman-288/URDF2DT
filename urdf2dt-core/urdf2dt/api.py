"""Public Python API: open a robot, then read its tree, DH table, forward kinematics and Jacobian.

Everything the GUI, notebooks and scripts use goes through here (plan 4f.4). Angles are
radians and lengths are metres (SI). Matrices are numpy arrays. ``q`` lists one value per
DH row, that is per movable joint of the chosen serial chain.

    import urdf2dt
    robot = urdf2dt.open_robot("robots/ur5/ur5_serial.urdf")
    T = robot.fk([0.0] * 6)        # 4x4 tool pose, Standard DH
    J = robot.jacobian([0.0] * 6)  # 6x6 geometric Jacobian, base frame
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from math import inf
from pathlib import Path
from typing import Sequence

import numpy as np

from urdf2dt.analysis.manipulability import Manipulability, manipulability
from urdf2dt.analysis.workspace import WorkspaceSample, sample_workspace
from urdf2dt.coupling import Coupling, coupling_of
from urdf2dt.edit import Edit, apply_edits
from urdf2dt.config import EditorConfig, load_config
from urdf2dt.dynamics import serial as _serial
from urdf2dt.dynamics.inertia import check_inertia
from urdf2dt.dh.dh_solver import DHSolverError, StandardDHSolver
from urdf2dt.dh.types import DHModel, DHRow, JointType, KinematicChain
from urdf2dt.ik import IKOptions, IKResult, get_backend
from urdf2dt.jacobian import geometric_jacobian
from urdf2dt.kinematics import dh_fk, dh_frame_transforms, urdf_fk, urdf_link_transforms
from urdf2dt.model.tree import KinematicTree
from urdf2dt.parser.urdf_input import URDFInput, URDFIssue
from urdf2dt.parser.urdf_parser import SerialURDFParser
from urdf2dt.parser.repair import repair_urdf
from urdf2dt.parser.urdf_tree import load_tree
from urdf2dt.parser.xacro_expand import expand_xacro, is_xacro
from urdf2dt.tree_pose import TreePose


@dataclass(frozen=True)
class Robot:
    """One robot opened from a URDF: the whole tree plus the serial chain used for DH."""

    name: str
    source_path: str | None
    tree: KinematicTree
    chain: KinematicChain
    model: DHModel
    warnings: tuple[URDFIssue, ...]
    coupling: Coupling | None = None  # set when joints on the chain are linked (mimic)

    @property
    def joint_names(self) -> tuple[str, ...]:
        """Names of the joints a person sets, in the order of ``q`` (linked joints follow them)."""
        return self.model.joint_names if self.coupling is None else self.coupling.names

    @property
    def joint_types(self) -> tuple[JointType, ...]:
        """Kind of each coordinate of ``q``."""
        return tuple(r.joint_type for r in self.model.rows) if self.coupling is None else self.coupling.types

    def row_values(self, q: Sequence[float]) -> list[float]:
        """Value of every DH row for ``q``; the same as ``q`` unless joints are linked."""
        return list(q) if self.coupling is None else self.coupling.expand(q).tolist()

    @property
    def dof(self) -> int:
        """Number of coordinates in ``q`` (independent movable joints on the chain)."""
        return len(self.joint_names)

    def dh_table(self) -> tuple[DHRow, ...]:
        """Standard DH rows (a, alpha, d, theta offset in SI and radians), one per movable joint."""
        return self.model.rows

    def fk(self, q: Sequence[float]) -> np.ndarray:
        """4x4 tool pose in the base frame from the Standard DH model."""
        return np.array(dh_fk(self.model, self.row_values(q)), dtype=float)

    def fk_urdf(self, q: Sequence[float]) -> np.ndarray:
        """4x4 tip pose from the URDF joint origins, independent of the DH rows."""
        return np.array(urdf_fk(self.chain, self.row_values(q)), dtype=float)

    def link_frames(self, q: Sequence[float]) -> list[np.ndarray]:
        """Pose of the base link and of each chain link after it, base frame."""
        return [np.array(T, dtype=float) for T in urdf_link_transforms(self.chain, self.row_values(q))]

    def dh_frames(self, q: Sequence[float]) -> list[np.ndarray]:
        """Pose of the DH frames F0..Fn, base frame."""
        return [np.array(T, dtype=float) for T in dh_frame_transforms(self.model, self.row_values(q))]

    def tree_pose(self) -> TreePose:
        """Poses of every link of the robot, also those off the chain (other arms, fingers, wheels)."""
        return TreePose.of(self.tree, self.chain.base_link, self.joint_names)

    def velocity_limits(self) -> np.ndarray:
        """<limit velocity> per coordinate, rad/s or m/s; inf where the file gives none."""
        limits = dict(self.tree.velocity_limits)
        return np.array([limits.get(name) or inf for name in self.joint_names], dtype=float)

    def effort_limits(self) -> np.ndarray:
        """<limit effort> per coordinate, N m or N; inf where the file gives none."""
        limits = dict(self.tree.effort_limits)
        return np.array([limits.get(name) or inf for name in self.joint_names], dtype=float)

    def coriolis(self, q: Sequence[float], qd: Sequence[float]) -> np.ndarray:
        """Coriolis and centrifugal torques C(q, qd) qd, N m (no gravity)."""
        if self.coupling is None:
            return _serial.coriolis_torque(self._serial_dynamics(), q, qd)
        A = self.coupling.matrix
        return A.T @ _serial.coriolis_torque(self._serial_dynamics(), self.row_values(q), A @ np.asarray(qd, dtype=float))

    def jacobian(self, q: Sequence[float]) -> np.ndarray:
        """6 x dof geometric Jacobian (linear rows first) in the base frame."""
        full = np.array(geometric_jacobian(self.model, self.row_values(q)), dtype=float)
        return full if self.coupling is None else full @ self.coupling.matrix

    def manipulability(self, q: Sequence[float]) -> Manipulability:
        """Yoshikawa measure, condition number and singularity flag of the Jacobian at ``q``."""
        return manipulability(self.jacobian(q))

    def sample_workspace(self, count: int, *, seed: int = 0, batch_size: int = 20_000) -> WorkspaceSample:
        """Tool positions and manipulability at ``count`` random joint vectors within the limits."""
        lower, upper = self.joint_limits
        return sample_workspace(self.model, lower, upper, count, seed=seed, batch_size=batch_size,
                                coupling=self.coupling)

    @property
    def joint_limits(self) -> tuple[np.ndarray, np.ndarray]:
        """(lower, upper) per coordinate of ``q``; -inf and inf for continuous joints."""
        if self.coupling is not None:
            return self.coupling.lower.copy(), self.coupling.upper.copy()
        movable = [joint for joint in self.chain.joints if joint.joint_type != JointType.FIXED]
        lower = [joint.limit.lower if joint.limit is not None else -inf for joint in movable]
        upper = [joint.limit.upper if joint.limit is not None else inf for joint in movable]
        return np.array(lower, dtype=float), np.array(upper, dtype=float)

    def inertia_issues(self) -> tuple[URDFIssue, ...]:
        """Missing or physically invalid <inertial> data on the chain's moving-side links."""
        issues: list[URDFIssue] = []
        moved = False  # links fixed to the base before the first moving joint never enter the dynamics
        for joint in self.chain.joints:
            moved = moved or joint.joint_type != JointType.FIXED
            if moved:
                issues.extend(check_inertia(joint.child_link, self.tree.inertia_of(joint.child_link)))
        return tuple(issues)

    def _serial_dynamics(self) -> _serial.SerialDynamics:
        path = self.tree.path(self.chain.base_link, self.chain.tip_link)
        return _serial.SerialDynamics.from_inertias(self.chain, [self.tree.inertia_of(j.child) for j in path])

    def mass_matrix(self, q: Sequence[float]) -> np.ndarray:
        """dof x dof mass matrix M(q), kg m^2 (joint space, SI)."""
        full = _serial.mass_matrix(self._serial_dynamics(), self.row_values(q))
        return full if self.coupling is None else self.coupling.matrix.T @ full @ self.coupling.matrix

    def gravity(self, q: Sequence[float]) -> np.ndarray:
        """Gravity torques g(q) that hold the chain at rest, N m (N for prismatic joints)."""
        full = _serial.gravity_torque(self._serial_dynamics(), self.row_values(q))
        return full if self.coupling is None else self.coupling.matrix.T @ full

    def inverse_dynamics(self, q: Sequence[float], qd: Sequence[float], qdd: Sequence[float]) -> np.ndarray:
        """Joint torques tau = M(q) qdd + C(q, qd) qd + g(q); gravity along -z of the base frame."""
        if self.coupling is None:
            return _serial.inverse_dynamics(self._serial_dynamics(), q, qd, qdd)
        A = self.coupling.matrix
        return A.T @ _serial.inverse_dynamics(self._serial_dynamics(), self.row_values(q), A @ np.asarray(qd, dtype=float),
                                              A @ np.asarray(qdd, dtype=float))

    def forward_dynamics(self, q: Sequence[float], qd: Sequence[float], tau: Sequence[float]) -> np.ndarray:
        """Joint accelerations qdd = M^-1 (tau - C qd - g). Raises LinAlgError if M is singular."""
        if self.coupling is None:
            return _serial.forward_dynamics(self._serial_dynamics(), q, qd, tau)
        bias = self.inverse_dynamics(q, qd, [0.0] * self.dof)
        return np.linalg.solve(self.mass_matrix(q), np.asarray(tau, dtype=float) - bias)

    def ik(self, target: np.ndarray, seed: Sequence[float] | None = None, *, backend: str = "numeric",
           options: IKOptions | None = None) -> IKResult:
        """Joint vectors that place the tool at the 4x4 ``target`` pose (base frame), within limits.

        Solutions are distinct and sorted by distance from ``seed`` (nearest first). An
        unreachable target returns ``status == "unreachable"`` with no solutions; it does not raise.
        """
        lower, upper = self.joint_limits
        return get_backend(backend).solve(self.model, lower, upper, np.asarray(target, dtype=float),
                                          None if seed is None else np.asarray(seed, dtype=float),
                                          options if options is not None else IKOptions(), self.coupling)


def open_robot(source: str | Path | URDFInput, *, base: str | None = None, tip: str | None = None,
               config: EditorConfig | None = None, repair: bool = False, estimate_mass: bool = False,
               edits: Sequence[Edit] = ()) -> Robot:
    """Open a URDF file and build the Standard DH model of the chain ``base`` -> ``tip``.

    ``base`` defaults to the root above ``tip``. ``tip`` defaults to the only leaf link below
    the root; a robot with several leaves needs ``tip`` (the error lists them). ``repair`` fixes what
    ``repair_urdf`` can and lists each fix in ``warnings``; ``estimate_mass`` fills in missing
    <inertial> data from the shapes (an estimate, also listed). A .xacro file is expanded first. Raises
    ``URDFTreeError`` for invalid files and ``ValueError`` for a bad selection.
    """
    tree = read_tree(source, repair=repair, estimate_mass=estimate_mass, edits=edits)
    selected_tip = tip if tip is not None else _default_tip(tree, base)
    document = tree.serial_document(base, selected_tip, allow_mimic=True)
    effective = config if config is not None else load_config()
    chain = SerialURDFParser().parse(document, effective)
    warnings = tree.warnings
    try:
        model = StandardDHSolver().solve(chain, effective)
    except DHSolverError as exc:
        if exc.code != "ill_conditioned_axes":
            raise
        # Axes a rounding residue away from parallel (1.5708 for pi/2): solve them as parallel and say so.
        solver = StandardDHSolver(snap_near_parallel=True)
        model = solver.solve(chain, effective)
        warnings = warnings + tuple(
            URDFIssue("axes_treated_parallel",
                      f"Axes of '{a}' and '{b}' are {sine:.1e} rad from parallel (rounding in the file); "
                      "the DH model treats them as parallel.", a)
            for a, b, sine in solver.snapped)
    return Robot(
        name=tree.robot_name,
        source_path=tree.source.source_path,
        tree=tree,
        chain=chain,
        model=model,
        warnings=warnings,
        coupling=coupling_of(tree, tree.path(chain.base_link, chain.tip_link)),
    )


def read_tree(source: str | Path | URDFInput, *, repair: bool = False, estimate_mass: bool = False,
              edits: Sequence[Edit] = ()) -> KinematicTree:
    """The whole robot in a .urdf or .xacro file, with the repairs, changes and mass estimates asked for."""
    if not isinstance(source, URDFInput) and is_xacro(source):
        source = expand_xacro(source)
    notes: tuple[URDFIssue, ...] = ()
    if repair:
        source, notes = repair_urdf(source)
    if edits:
        source, changed = apply_edits(source if isinstance(source, URDFInput) else URDFInput.from_path(source), edits)
        notes += changed
    tree = load_tree(source)
    if estimate_mass:
        from urdf2dt.dynamics.estimate import with_estimated_masses  # reads meshes: only when asked for

        tree, estimated = with_estimated_masses(tree)
        notes += estimated
    return replace(tree, warnings=notes + tree.warnings) if notes else tree


class TipChoiceError(ValueError):
    """Several leaves below the base: the caller must pick one (``leaves``, sorted)."""

    def __init__(self, base: str, leaves: list[str]):
        self.base = base
        self.leaves = sorted(leaves)
        super().__init__(f"Choose tip= from the leaves below '{base}': {', '.join(self.leaves)}.")


# Leaf names that mark the end of an arm, and names of side branches (fingers, sensors, wheels).
_TIP_WORDS = ("tool0", "tcp", "end_effector", "endeffector", "ee_link", "ee", "flange", "tool", "hand", "tip", "link8")
_SIDE_WORDS = ("finger", "knuckle", "camera", "sensor", "laser", "lidar", "imu", "wheel", "caster", "thumb", "palm",
               "optical", "depth", "rgb", "head", "gripper_pad", "pad")


def suggest_tip(tree: KinematicTree, base: str | None = None) -> str:
    """The leaf to use as tip when the user has not chosen one: the end of the longest moving chain.

    Leaves named like fingers or sensors come last; then the most moving joints from ``base`` (or
    the first root), then an end-of-arm name such as tool0 or flange, then the longer path, then
    the name. A robot with a single leaf gets that leaf.
    """
    return tip_choices(tree, base)[0]


def tip_choices(tree: KinematicTree, base: str | None = None) -> list[str]:
    """Every leaf below ``base`` (or the first root), best tip first (see ``suggest_tip``)."""
    start = base if base is not None else tree.roots[0]
    leaves = _leaves(tree, start)

    def rank(leaf: str) -> tuple:
        path = tree.path(start, leaf)
        name = leaf.lower()
        tip_word = next((i for i, w in enumerate(_TIP_WORDS) if w in name), len(_TIP_WORDS))
        side = any(w in name for w in _SIDE_WORDS)
        moving = sum(1 for j in path if j.movable and j.mimic is None)
        return (side, -moving, tip_word, -len(path), leaf)

    return sorted(leaves, key=rank)


def _leaves(tree: KinematicTree, start: str) -> list[str]:
    leaves: list[str] = []
    pending = [start]
    while pending:
        link = pending.pop()
        children = tree.children(link)
        if not children:
            leaves.append(link)
        pending.extend(j.child for j in children)
    return sorted(leaves)


def _default_tip(tree: KinematicTree, base: str | None) -> str:
    """The single leaf below ``base`` (or below the first root); several leaves need an explicit tip."""
    start = base if base is not None else tree.roots[0]
    leaves: list[str] = []
    pending = [start]
    while pending:
        link = pending.pop()
        children = tree.children(link)
        if not children:
            leaves.append(link)
        pending.extend(j.child for j in children)
    if len(leaves) != 1:
        raise TipChoiceError(start, leaves)
    return leaves[0]
