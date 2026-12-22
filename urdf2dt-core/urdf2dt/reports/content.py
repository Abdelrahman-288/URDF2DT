"""Report content: inputs, versions and results of one pose of one robot (plan phase 6).

Every number a report shows is computed here, once. The HTML and PDF renderers only lay the
content out. The content is a function of the inputs and the versions; the digest is a SHA-256 of
the content, so the same inputs give the same digest. The generation time is not part of the
content: the renderers take it as a separate argument.
"""

from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

from urdf2dt.api import Robot
from urdf2dt.dh.types import JointType
from urdf2dt.version import APP_VERSION

FORMAT_VERSION = 1
MIN_PRECISION, MAX_PRECISION = 0, 12
# A singular Jacobian's condition number above this is shown as a bound, not a raw 1e18 (as the web UI does).
SINGULAR_CONDITION_CAP = 1e12
ANGLE_UNITS = ("rad", "deg")


@dataclass(frozen=True)
class Table:
    title: str
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class Section:
    title: str
    items: tuple[tuple[str, str], ...] = ()
    tables: tuple[Table, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Versions:
    app: str
    git_commit: str
    python: str
    numpy: str
    report_format: int = FORMAT_VERSION


@dataclass(frozen=True)
class ReportContent:
    title: str
    sections: tuple[Section, ...]

    @property
    def digest(self) -> str:
        """SHA-256 of the canonical JSON of the content (no generation time)."""
        text = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()


def current_versions() -> Versions:
    """The versions of this build. The git commit is "unknown" where git or a repository is missing."""
    return Versions(app=APP_VERSION, git_commit=_git_commit(), python=platform.python_version(), numpy=np.__version__)


def _git_commit() -> str:
    try:
        done = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=Path(__file__).resolve().parent,
                              capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    commit = done.stdout.strip()
    return commit if done.returncode == 0 and commit else "unknown"


def format_number(value: float, precision: int) -> str:
    """Fixed point with the chosen decimals; exponent form from 1e7; no minus sign on a zero that rounds away."""
    if math.isnan(value):
        return "—"
    if math.isinf(value):
        return "∞" if value > 0 else "-∞"
    if abs(value) >= 1e7:
        return f"{value:.{min(precision, 6)}e}"
    text = f"{value:.{precision}f}"
    return text if float(text) != 0.0 else f"{0.0:.{precision}f}"


def _check_precision(precision: int) -> None:
    if not isinstance(precision, int) or isinstance(precision, bool) or not MIN_PRECISION <= precision <= MAX_PRECISION:
        raise ValueError(f"precision must be a whole number from {MIN_PRECISION} to {MAX_PRECISION}")


def build_content(robot: Robot, q: Sequence[float], *, precision: int = 4, angle_unit: str = "rad",
                  versions: Versions | None = None) -> ReportContent:
    """The report content for joint values ``q`` (SI: rad, or m for prismatic joints)."""
    _check_precision(precision)
    if angle_unit not in ANGLE_UNITS:
        raise ValueError("angle_unit must be 'rad' or 'deg'")
    if len(q) != robot.dof:
        raise ValueError(f"q needs {robot.dof} values, got {len(q)}")
    qs = [float(v) for v in q]
    qv = np.asarray(qs, dtype=float)
    versions = versions or current_versions()
    deg = angle_unit == "deg"
    rows = robot.dh_table()
    prismatic = [row.joint_type == JointType.PRISMATIC for row in rows]
    prismatic_q = [kind == JointType.PRISMATIC for kind in robot.joint_types]  # q: linked joints have no entry

    def angle(value: float) -> float:
        return math.degrees(value) if deg else value

    def num(value: float) -> str:
        return format_number(float(value), precision)

    def joint(value: float, is_prismatic: bool) -> str:
        return f"{num(value if is_prismatic else angle(value))} {'m' if is_prismatic else angle_unit}"

    source = robot.tree.source.content
    inputs = Section(
        title="Inputs",
        items=(
            ("Robot", robot.name),
            ("Source file", robot.source_path or "not from a file"),
            ("URDF content SHA-256", hashlib.sha256(source).hexdigest()),
            ("Base link", robot.chain.base_link),
            ("Tip link", robot.chain.tip_link),
            ("Degrees of freedom", str(robot.dof)),
            ("Decimal places", str(precision)),
            ("Angle unit", angle_unit),
        ),
        tables=(Table("Joint values", ("Joint", "Value"),
                      tuple((name, joint(v, p)) for name, v, p in zip(robot.joint_names, qv, prismatic))),),
    )
    versions_section = Section(
        title="Versions",
        items=(
            ("Application", versions.app),
            ("Git commit", versions.git_commit),
            ("Python", versions.python),
            ("numpy", versions.numpy),
            ("Report format", str(versions.report_format)),
        ),
    )

    dh_table = Table(
        "Standard DH table",
        ("Joint", "a (m)", f"alpha ({angle_unit})", "d (m)", f"theta offset ({angle_unit})"),
        tuple((row.joint_name, num(row.a), num(angle(row.alpha)), num(row.d), num(angle(row.theta_offset)))
              for row in rows),
    )
    dh_section = Section(title="Kinematic model", tables=(dh_table,),
                         notes=("Standard DH; the rows come from the serial chain of the URDF.",))

    tool = robot.fk(qs)
    rotation = Table("Tool rotation (dimensionless)", ("Row", "x", "y", "z"),
                     tuple((f"{i + 1}", num(tool[i, 0]), num(tool[i, 1]), num(tool[i, 2])) for i in range(3)))
    fk_section = Section(
        title="Forward kinematics",
        items=(("Tool position x (m)", num(tool[0, 3])), ("Tool position y (m)", num(tool[1, 3])),
               ("Tool position z (m)", num(tool[2, 3]))),
        tables=(rotation,),
    )

    jac = robot.jacobian(qs)
    jac_names = ("vx", "vy", "vz", "wx", "wy", "wz")
    jac_table = Table(
        "Jacobian (base frame; joint units as in q)",
        ("Row", *robot.joint_names),
        tuple((jac_names[i], *(num(jac[i, j]) for j in range(robot.dof))) for i in range(6)),
    )
    m = robot.manipulability(qs)
    if math.isinf(m.condition_number):
        cond = "∞"
    elif m.singular and m.condition_number > SINGULAR_CONDITION_CAP:
        cond = "≥ 1e12 (singular)"
    else:
        cond = num(m.condition_number)
    jac_section = Section(
        title="Jacobian and manipulability",
        items=(("Manipulability w (Yoshikawa)", num(m.yoshikawa)),
               ("Condition number", cond),
               ("Smallest singular value", num(m.smallest_singular_value)),
               ("Singular", "yes" if m.singular else "no"),
               ("Singular threshold (smallest singular value)", num(m.threshold))),
        tables=(jac_table,),
        notes=("The Jacobian uses SI joint values: rad for revolute joints, m for prismatic joints.",),
    )

    dynamics = _dynamics_section(robot, qs, num)
    validation = _validation_section(robot, qs, precision)
    title = f"URDF2DT report: {robot.name}"
    return ReportContent(title=title, sections=(inputs, versions_section, dh_section, fk_section, jac_section,
                                                dynamics, validation))


def _dynamics_section(robot: Robot, q: list[float], num) -> Section:
    gravity = robot.gravity(q)
    names = robot.joint_names
    gravity_table = Table("Gravity torque at this pose (N m; N for prismatic joints)", ("Joint", "Value"),
                          tuple((names[i], num(gravity[i])) for i in range(robot.dof)))
    mass = robot.mass_matrix(q)
    mass_table = Table("Mass matrix (kg m^2; kg for prismatic joints)", ("", *names),
                       tuple((names[i], *(num(mass[i, j]) for j in range(robot.dof))) for i in range(robot.dof)))
    return Section(title="Dynamics at this pose", tables=(gravity_table, mass_table),
                   notes=("Gravity is -9.81 m/s^2 along the base -z axis.",))


def _validation_section(robot: Robot, q: list[float], precision: int) -> Section:
    difference = float(np.max(np.abs(robot.fk(q) - robot.fk_urdf(q))))
    mass = robot.mass_matrix(q)
    mass_ok = bool(np.all(np.linalg.eigvalsh((mass + mass.T) / 2) > 0.0)) if mass.size else False
    reasons: list[str] = []
    if difference > 1e-9:
        reasons.append(f"DH forward kinematics differs from the URDF joint origins by {format_number(difference, precision)} (m, rad)")
    if not mass_ok:
        reasons.append("the mass matrix is not positive definite here (usually missing or zero <inertial> data)")
    reasons += [f"import warning {issue.code}: {issue.message}" for issue in robot.warnings]
    reasons += [f"inertia {issue.code}: {issue.message}" for issue in robot.inertia_issues()]
    if not reasons:
        status = "passed"
    elif difference > 1e-9 or not mass_ok:
        status = "not passed"
    else:
        status = "passed with warnings"
    return Section(
        title="Validation",
        items=(("Status", status),
               ("DH forward kinematics vs URDF (max difference, m or rad)", format_number(difference, precision)),
               ("Mass matrix positive definite", "yes" if mass_ok else "no")),
        notes=tuple(reasons) if reasons else ("No issues found.",),
    )
