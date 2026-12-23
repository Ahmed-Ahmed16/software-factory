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
    if not changed:
        raise ValueError("no changed files, so there is no level to give")
    if settings.default_level == Level.READ_CODE:
        return Level.READ_CODE
    return min(_level_of(path, settings) for path in changed)


def _level_of(path: str, settings: Settings) -> Level:
    # Risky comes first: a rules file can be plain text and still be risky.
    if matches_any(path, settings.risky):
        return Level.APPROVE
    if matches_any(path, settings.docs):
        return Level.DOCS
    return Level.AGENTS_MERGE
