"""Manipulability, condition number and singularity of the geometric Jacobian.

The Jacobian is 6 x n. Its linear rows are in metres per unit of joint motion and its angular
rows in radians per unit of joint motion, so singular values mix metres and radians. Values
are exact for a given Jacobian, but their size depends on the link lengths. Compare them only
for the same robot.

Yoshikawa's measure is w = sqrt(det(J J^T)) for n >= 6 and, for fewer joints than task
dimensions (n < 6, for example SCARA), the product of the n singular values, which is
sqrt(det(J^T J)). The condition number is sigma_max / sigma_min. A pose is singular when the
smallest singular value is below ``SINGULAR_THRESHOLD`` (1e-3, mixed m and rad).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SINGULAR_THRESHOLD = 1e-3


@dataclass(frozen=True)
class Manipulability:
    """Measures at one configuration. ``condition_number`` is ``inf`` exactly at sigma_min == 0."""

    yoshikawa: float
    condition_number: float
    smallest_singular_value: float
    singular: bool
    threshold: float = SINGULAR_THRESHOLD


def singular_values_batch(jacobians: np.ndarray) -> np.ndarray:
    """Singular values of each Jacobian in a (N, 6, n) batch, largest first, shape (N, min(6, n))."""
    return np.linalg.svd(np.asarray(jacobians, dtype=float), compute_uv=False)


def manipulability_batch(jacobians: np.ndarray, threshold: float = SINGULAR_THRESHOLD):
    """Yoshikawa measure, condition number, smallest singular value and singular flag, per Jacobian."""
    sigma = singular_values_batch(jacobians)
    largest, smallest = sigma[:, 0], sigma[:, -1]
    yoshikawa = np.prod(sigma, axis=1)
    condition = np.full(sigma.shape[0], np.inf)
    np.divide(largest, smallest, out=condition, where=smallest > 0.0)
    return yoshikawa, condition, smallest, smallest < threshold


def manipulability(jacobian: np.ndarray, threshold: float = SINGULAR_THRESHOLD) -> Manipulability:
    """Manipulability of one 6 x n Jacobian."""
    matrix = np.asarray(jacobian, dtype=float)
    if matrix.ndim != 2 or matrix.shape[0] != 6 or matrix.shape[1] < 1:
        raise ValueError(f"expected a 6 x n Jacobian, got shape {matrix.shape}")
    yoshikawa, condition, smallest, singular = manipulability_batch(matrix[np.newaxis], threshold)
    return Manipulability(
        yoshikawa=float(yoshikawa[0]), condition_number=float(condition[0]),
        smallest_singular_value=float(smallest[0]), singular=bool(singular[0]), threshold=threshold,
    )
