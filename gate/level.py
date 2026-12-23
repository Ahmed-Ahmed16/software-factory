"""Decide the level of a change from the files it touches."""

from collections.abc import Sequence
from enum import IntEnum

from gate.paths import matches_any
from gate.settings import Settings


class Level(IntEnum):
    """Lower is stricter, so the strictest of several levels is the smallest."""

    READ_CODE = 1
    APPROVE = 2
    AGENTS_MERGE = 3
    DOCS = 4


def level_for(changed: Sequence[str], settings: Settings) -> Level:
    """Return the strictest level that any changed file needs."""
    raise NotImplementedError("the owner writes this one")
