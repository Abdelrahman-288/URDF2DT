"""One place that counts links, so every screen shows the same number (plan 4c)."""

from __future__ import annotations

from typing import Iterable


def link_count(links: Iterable[str]) -> int:
    """Number of distinct link names: base and tip included, fixed-joint links included."""
    return len(set(links))
