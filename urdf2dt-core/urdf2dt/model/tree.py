"""Kinematic tree of a URDF robot: links, joints, branches, fixed and mimic joints, several roots.

The tree keeps the normalized joint values the serial validator produces, so a serial
chain read out of it (``KinematicTree.serial_document``) reaches the DH kernel with the
same fields as before. The tree itself has no DH or solver code.
"""

from __future__ import annotations

from dataclasses import dataclass

from urdf2dt.dh.types import JointType
from urdf2dt.dynamics.inertia import LinkInertia
from urdf2dt.parser.urdf_input import URDFInput, URDFIssue
from urdf2dt.parser.urdf_validator import ValidatedJoint, ValidatedURDF


class URDFTreeError(ValueError):
    """Raised when a tree cannot be loaded or a requested serial chain does not exist."""

    def __init__(self, errors: tuple[URDFIssue, ...]):
        self.errors = errors
        super().__init__("; ".join(e.message for e in errors))


@dataclass(frozen=True, slots=True)
class Mimic:
    """Joint value is ``multiplier * value(joint) + offset`` (URDF <mimic>)."""

    joint: str
    multiplier: float
    offset: float


@dataclass(frozen=True, slots=True)
class TreeJoint:
    """One URDF joint with its normalized fields and an optional mimic coupling."""

    joint: ValidatedJoint
    mimic: Mimic | None = None

    @property
    def name(self) -> str:
        return self.joint.name

    @property
    def parent(self) -> str:
        return self.joint.parent

    @property
    def child(self) -> str:
        return self.joint.child

    @property
    def joint_type(self) -> JointType:
        return self.joint.joint_type

    @property
    def movable(self) -> bool:
        """True for revolute, continuous and prismatic joints."""
        return self.joint.joint_type != JointType.FIXED

    @property
    def actuated(self) -> bool:
        """A free coordinate: movable and not driven by a mimic coupling."""
        return self.movable and self.mimic is None


@dataclass(frozen=True, slots=True)
class KinematicTree:
    """Whole robot as a forest: every link and joint, document order kept.

    Built by ``urdf2dt.parser.urdf_tree.load_tree``; each link has at most one parent
    joint, so a serial chain is the unique path from a root to a tip.
    """

    robot_name: str
    source: URDFInput
    links: tuple[str, ...]
    joints: tuple[TreeJoint, ...]
    warnings: tuple[URDFIssue, ...] = ()
    # (link name, parsed <inertial> or None) in document order; checked by dynamics, not on load.
    inertials: tuple[tuple[str, LinkInertia | None], ...] = ()
    velocity_limits: tuple[tuple[str, float], ...] = ()  # (joint, <limit velocity>) where the file gives one
    effort_limits: tuple[tuple[str, float], ...] = ()    # (joint, <limit effort>), N m or N, likewise

    @property
    def roots(self) -> tuple[str, ...]:
        """Links with no parent joint, in document order (several for a multi-base scene)."""
        parented = {j.child for j in self.joints}
        return tuple(link for link in self.links if link not in parented)

    @property
    def actuated_joint_names(self) -> tuple[str, ...]:
        """Independent coordinates in document order; mimic joints are excluded."""
        return tuple(j.name for j in self.joints if j.actuated)

    def inertia_of(self, link: str) -> LinkInertia | None:
        """The link's parsed <inertial>, or None when the link has none."""
        self._require_link(link)
        return next((value for name, value in self.inertials if name == link), None)

    def parent_joint(self, link: str) -> TreeJoint | None:
        """The joint that places ``link``, or None for a root."""
        self._require_link(link)
        return next((j for j in self.joints if j.child == link), None)

    def children(self, link: str) -> tuple[TreeJoint, ...]:
        """Joints leaving ``link``, in document order (more than one at a branch)."""
        self._require_link(link)
        return tuple(j for j in self.joints if j.parent == link)

    def path(self, base: str, tip: str) -> tuple[TreeJoint, ...]:
        """Joints from ``base`` down to ``tip``; raises if ``tip`` is not below ``base``."""
        self._require_link(base)
        self._require_link(tip)
        if base == tip:
            raise URDFTreeError((URDFIssue("empty_chain", f"Base and tip are both '{base}'.", base),))
        reversed_path: list[TreeJoint] = []
        current = tip
        while current != base:
            joint = self.parent_joint(current)
            if joint is None:
                raise URDFTreeError((URDFIssue(
                    "not_below_base", f"Link '{tip}' is not below base '{base}'.", tip),))
            reversed_path.append(joint)
            current = joint.parent
        return tuple(reversed(reversed_path))

    def serial_document(self, base: str | None, tip: str, *, allow_mimic: bool = False) -> ValidatedURDF:
        """Serial chain base -> tip as the validated document the DH kernel consumes.

        ``base=None`` uses the root above ``tip``. Branches off the path are dropped.
        Mimic joints on the path are rejected unless ``allow_mimic``: the DH kernel has no coupled
        coordinates, so the caller must then drive those rows itself (``urdf2dt.coupling``).
        """
        self._require_link(tip)
        if base is None:
            base = self._root_above(tip)
        joints = self.path(base, tip)
        for joint in joints:
            if joint.mimic is not None and not allow_mimic:
                raise URDFTreeError((URDFIssue(
                    "mimic_on_serial_path",
                    f"Joint '{joint.name}' is a mimic joint on the serial path; the DH kernel cannot use it.",
                    joint.name),))
        if not any(j.movable for j in joints):
            raise URDFTreeError((URDFIssue(
                "no_movable_joints", "The serial chain has no movable joint.", base),))
        links = (base, *(j.child for j in joints))
        return ValidatedURDF(self.source, self.robot_name, links, tuple(j.joint for j in joints))

    def _root_above(self, link: str) -> str:
        current = link
        while (joint := self.parent_joint(current)) is not None:
            current = joint.parent
        return current

    def _require_link(self, link: str) -> None:
        if link not in self.links:
            raise URDFTreeError((URDFIssue("unknown_link", f"Unknown link '{link}'.", link),))
