"""Number display rules shared by the API responses (plan 4c): chosen precision, degree or radian."""

from __future__ import annotations

import math

DEFAULT_PRECISION = 4
MAX_PRECISION = 12


def decimal(value: float, precision: int = DEFAULT_PRECISION) -> str:
    """Fixed-point text with ``precision`` decimals; a value that rounds to zero has no minus sign."""
    if type(precision) is not int or not 0 <= precision <= MAX_PRECISION:
        raise ValueError(f"precision must be an integer from 0 to {MAX_PRECISION}")
    text = f"{value:.{precision}f}"
    if float(text) == 0.0:
        return f"{0.0:.{precision}f}"
    return text


def angle_display(value_rad: float, unit: str = "rad", precision: int = DEFAULT_PRECISION) -> str:
    """An angle in radians shown in radians or in degrees."""
    if unit == "rad":
        return decimal(value_rad, precision)
    if unit == "deg":
        return decimal(math.degrees(value_rad), precision)
    raise ValueError("unit must be 'rad' or 'deg'")
