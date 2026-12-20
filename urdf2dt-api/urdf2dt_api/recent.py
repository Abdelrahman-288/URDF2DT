"""Recent items: only the ones that still exist (plan 4c, first bug)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Mapping


def visible_recent(records: Iterable[Mapping[str, str]]) -> list[Mapping[str, str]]:
    """Keep the records whose ``path`` is an existing file, in their original order."""
    return [record for record in records if Path(record["path"]).is_file()]
