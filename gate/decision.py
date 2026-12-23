"""Decide whether a change has everything its level needs."""

from collections.abc import Sequence
from dataclasses import dataclass

from gate.level import Level, level_for
from gate.paths import matches_any
from gate.review import ReviewError, review_of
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

    `trusted_comments` run from old to new and hold only comments by people
    whose reviews count. `approved_commit` is the commit the owner approved.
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
        review = review_of(change.commit, trusted_comments)
    except ReviewError as error:
        return _wait(f"Review record: {error}")
    if review is None:
        return _wait("No review record for the newest commit")
    if review.p0 or review.p1:
        return _wait(f"The review lists {review.p0} open P0 and {review.p1} open P1")

    if level is Level.AGENTS_MERGE and not review.risky:
        return Decision(True, "Level 3: reviewed")
    if review.kind == "fresh":
        return _wait("Level 2: needs a debate review")
    if not approved:
        return _wait("Level 2: waiting for the owner's approval")
    return Decision(True, "Level 2: reviewed and approved by the owner")


def _wait(message: str) -> Decision:
    return Decision(False, message)
