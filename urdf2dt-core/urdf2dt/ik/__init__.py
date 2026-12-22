"""Inverse kinematics behind a backend interface (plan section 3: every engine sits behind an adapter).

A backend takes the Standard-DH model, one (lower, upper) bound per coordinate (``-inf``/``inf``
for continuous joints), a 4x4 target pose and an optional seed. It returns an ``IKResult``.
``numeric`` is the built-in solver and always available. Other engines register here.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np

from urdf2dt.coupling import Coupling
from urdf2dt.dh.types import DHModel
from urdf2dt.ik.numeric import IKOptions, IKResult, solve_numeric


class IKBackend(Protocol):
    """Adapter interface for an inverse-kinematics engine."""

    name: str

    def solve(self, model: DHModel, lower: np.ndarray, upper: np.ndarray, target: np.ndarray,
              seed: np.ndarray | None, options: IKOptions, coupling: Coupling | None = None) -> IKResult: ...


class NumericIKBackend:
    """Built-in batched Levenberg-Marquardt solver with random restarts."""

    name = "numeric"

    def solve(self, model: DHModel, lower: np.ndarray, upper: np.ndarray, target: np.ndarray,
              seed: np.ndarray | None, options: IKOptions, coupling: Coupling | None = None) -> IKResult:
        return solve_numeric(model, lower, upper, target, seed, options, coupling)


_BACKENDS: dict[str, IKBackend] = {NumericIKBackend.name: NumericIKBackend()}


def available_backends() -> tuple[str, ...]:
    return tuple(sorted(_BACKENDS))


def get_backend(name: str) -> IKBackend:
    try:
        return _BACKENDS[name]
    except KeyError:
        raise ValueError(f"unknown IK backend '{name}'; available: {', '.join(available_backends())}") from None


__all__ = ["IKBackend", "IKOptions", "IKResult", "NumericIKBackend", "available_backends", "get_backend"]
