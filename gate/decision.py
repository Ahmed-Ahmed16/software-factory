"""Decide whether a change has everything its level needs."""

from collections.abc import Sequence
from dataclasses import dataclass

from gate.level import Level, level_for
from gate.paths import matches_any
from gate.review import ReviewError, reviews_of
from gate.settings import Settings


@dataclass(frozen=True)
class Change:
    commit: str
    files: tuple[str, ...]
    # Where renamed files came from. Moving a file out of a risky folder is risky.
    old_names: tuple[str, ...] = ()


@dataclass(frozen=True)
class Decision:
    ready: bool
    message: str


def decide(
    change: Change,
    settings: Settings,
    trusted_comments: Sequence[str],
    approved_commit: str | None,
) -> Decision:
    """Say whether the change may merge, or name the first thing it lacks.

    `trusted_comments` holds only comments by people whose reviews count.
    `approved_commit` is the commit the owner approved.
    """
    level = level_for(change.files + change.old_names, settings)
    if level is Level.DOCS:
        return Decision(True, "Docs only")

    counted = [path for path in change.files if not matches_any(path, settings.generated)]
    if len(counted) > settings.max_files:
        return _wait(f"{len(counted)} files changed and the limit is {settings.max_files}. Split it")

    approved = approved_commit == change.commit
    if level is Level.READ_CODE:
        if approved:
            return Decision(True, "Level 1: read and approved by the owner")
        return _wait("Level 1: waiting for the owner to read the code")

    try:
        reviews = reviews_of(change.commit, trusted_comments)
    except ReviewError as error:
        return _wait(f"Unreadable review record. Correct the comment: {error}")
    if not reviews:
        return _wait("No review record for the newest commit")
    p0 = max(review.p0 for review in reviews)
    p1 = max(review.p1 for review in reviews)
    if p0 or p1:
        return _wait(f"A review lists open P0 or P1 problems (P0: {p0}, P1: {p1})")

    if level is Level.AGENTS_MERGE and not any(review.risky for review in reviews):
        return Decision(True, "Level 3: reviewed")
    if settings.risky_review == "debate" and all(review.kind == "fresh" for review in reviews):
        return _wait("Level 2: needs a debate review")
    if not approved:
        return _wait("Level 2: waiting for the owner's approval")
    return Decision(True, "Level 2: reviewed and approved by the owner")


def _wait(message: str) -> Decision:
    return Decision(False, message)
