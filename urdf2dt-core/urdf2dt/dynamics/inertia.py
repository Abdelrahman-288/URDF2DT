"""Link inertial data from URDF <inertial> elements (phase 3, step 1).

Values are SI: mass in kg, centre of mass in m, inertia about the centre of mass in kg m^2,
all expressed in the link frame (the URDF inertial origin rotation is applied). Missing or
invalid data never raises: it is replaced by zero and reported by ``check_inertia``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from xml.etree.ElementTree import Element

import numpy as np

from urdf2dt.parser.urdf_input import URDFIssue

# Principal-moment and positive-definiteness checks use this relative tolerance.
_REL_TOL = 1e-12


@dataclass(frozen=True, slots=True)
class LinkInertia:
    """Mass, centre of mass and 3x3 inertia about the centre of mass, all in the link frame."""

    mass: float
    com: tuple[float, float, float]
    inertia: tuple[tuple[float, float, float], ...]

    def inertia_matrix(self) -> np.ndarray:
        return np.array(self.inertia, dtype=float)

    def com_vector(self) -> np.ndarray:
        return np.array(self.com, dtype=float)


def read_inertial(link: Element) -> LinkInertia | None:
    """Parse the <inertial> child of a <link>; None when absent. Bad numbers become NaN."""
    element = link.find("inertial")
    if element is None:
        return None
    mass_el = element.find("mass")
    inertia_el = element.find("inertia")
    origin = element.find("origin")
    mass = _numbers(mass_el.get("value") if mass_el is not None else None, 1)[0]
    xyz = _numbers(origin.get("xyz") if origin is not None else "0 0 0", 3)
    rpy = _numbers(origin.get("rpy") if origin is not None else "0 0 0", 3)
    keys = ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")
    if inertia_el is None:
        values = [math.nan] * 6
    else:
        values = [_numbers(inertia_el.get(k), 1)[0] for k in keys]
    ixx, ixy, ixz, iyy, iyz, izz = values
    local = np.array([[ixx, ixy, ixz], [ixy, iyy, iyz], [ixz, iyz, izz]], dtype=float)
    rotation = _rpy_matrix(rpy)
    in_link = rotation @ local @ rotation.T
    return LinkInertia(float(mass), tuple(float(v) for v in xyz),
                       tuple(tuple(float(v) for v in row) for row in in_link))


def check_inertia(link: str, inertia: LinkInertia | None) -> tuple[URDFIssue, ...]:
    """Problems with one link's inertial data. Empty tuple when the data is physically usable."""
    if inertia is None:
        return (URDFIssue("inertial_missing", f"Link '{link}' has no <inertial>; treated as massless.", link),)
    values = np.concatenate([[inertia.mass], inertia.com, inertia.inertia_matrix().ravel()])
    if not np.all(np.isfinite(values)):
        return (URDFIssue("inertial_invalid_number", f"Link '{link}' has a missing or non-numeric inertial value; treated as massless.", link),)
    issues: list[URDFIssue] = []
    if inertia.mass < 0:
        issues.append(URDFIssue("mass_negative", f"Link '{link}' has negative mass; treated as massless.", link))
        return tuple(issues)
    if inertia.mass == 0:
        issues.append(URDFIssue("mass_zero", f"Link '{link}' has zero mass.", link))
    matrix = inertia.inertia_matrix()
    if not np.any(matrix):
        if inertia.mass > 0:
            issues.append(URDFIssue("inertia_zero", f"Link '{link}' has mass but zero inertia.", link))
        return tuple(issues)
    if not np.allclose(matrix, matrix.T, rtol=0, atol=_REL_TOL * np.abs(matrix).max()):
        issues.append(URDFIssue("inertia_asymmetric", f"Link '{link}' inertia matrix is not symmetric.", link))
    principal = np.linalg.eigvalsh((matrix + matrix.T) / 2)
    if principal[0] <= _REL_TOL * max(principal[-1], 1e-300):
        issues.append(URDFIssue("inertia_not_positive_definite",
                                f"Link '{link}' inertia is not positive definite.", link))
    elif principal[0] + principal[1] < principal[2] * (1 - 1e-9):
        issues.append(URDFIssue("inertia_triangle_violated",
                                f"Link '{link}' principal moments violate the triangle inequality.", link))
    return tuple(issues)


def usable(inertia: LinkInertia | None) -> LinkInertia:
    """The values used in the dynamics: zero for absent, invalid or negative-mass data."""
    if inertia is None:
        return LinkInertia(0.0, (0.0, 0.0, 0.0), ((0.0,) * 3,) * 3)
    values = np.concatenate([[inertia.mass], inertia.com, inertia.inertia_matrix().ravel()])
    if not np.all(np.isfinite(values)) or inertia.mass < 0:
        return LinkInertia(0.0, (0.0, 0.0, 0.0), ((0.0,) * 3,) * 3)
    return inertia


def _numbers(raw: str | None, count: int) -> list[float]:
    if raw is None:
        return [math.nan] * count
    parts = raw.split()
    if len(parts) != count:
        return [math.nan] * count
    try:
        return [float(p) for p in parts]
    except ValueError:
        return [math.nan] * count


def _rpy_matrix(rpy: list[float]) -> np.ndarray:
    """URDF roll-pitch-yaw (fixed axes): R = Rz(yaw) Ry(pitch) Rx(roll)."""
    if not np.all(np.isfinite(rpy)):
        return np.eye(3)
    r, p, y = rpy
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return rz @ ry @ rx
