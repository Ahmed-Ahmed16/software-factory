"""Read and write the review record that a reviewer leaves on a pull request.

The format is described in templates/review-record.md.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

FIRST_KEY = "factory-review"
KEYS = {FIRST_KEY, "commit", "kind", "p0", "p1", "risky", "reason"}
KINDS = {"fresh", "debate", "fallback"}
# The two words wherever they stand, with nothing but signs or spaces between.
MENTION = re.compile(r"factory[\W_]*review", re.IGNORECASE)


class ReviewError(ValueError):
    """A review record can not be read. The message says what to fix."""


@dataclass(frozen=True)
class Review:
    commit: str
    kind: str
    p0: int
    p1: int
    risky: bool
    reason: str


def reviews_of(commit: str, comments: Sequence[str]) -> list[Review]:
    """Return every record for this commit. Comments run from old to new.

    All of them count, so a clean record posted later can not cancel a problem
    that somebody reported. A record that can not be read is an error until a
    readable one for this commit follows it.
    """
    found: list[Review] = []
    for comment in reversed(comments):
        try:
            review = parse(comment)
        except ReviewError:
            if not found:
                raise
            continue
        if review is not None and review.commit == commit:
            found.append(review)
    return found


def parse(comment: str) -> Review | None:
    """Read the record in one comment, or return None when it mentions none.

    A comment that mentions a record must hold exactly one that can be read.
    Skipping anything else could leave an older, cleaner review in force. There
    is no list of allowed shapes here, because a list always misses one.
    """
    mentions = len(MENTION.findall(comment))
    if mentions == 0:
        return None
    if mentions > 1:
        raise ReviewError(f"write {FIRST_KEY} only once in a comment")
    lines = [line.strip() for line in comment.splitlines()]
    starts = [n for n, line in enumerate(lines) if line.startswith(f"{FIRST_KEY}:")]
    if not starts:
        raise ReviewError("write the record as plain lines, as in the template")

    found: dict[str, str] = {}
    for line in lines[starts[0] :]:
        key, colon, value = line.partition(":")
        if not colon or key not in KEYS:
            break
        if key in found:
            raise ReviewError(f"{key} appears twice in the review record")
        found[key] = value.strip()
    if missing := sorted(KEYS - found.keys()):
        raise ReviewError(f"missing from the review record: {', '.join(missing)}")

    if found[FIRST_KEY] != "1":
        raise ReviewError(f"{FIRST_KEY} must be 1")
    if not re.fullmatch(r"[0-9a-f]{40}", found["commit"]):
        raise ReviewError("commit must be the full 40 character id")
    if found["kind"] not in KINDS:
        raise ReviewError(f"kind must be one of: {', '.join(sorted(KINDS))}")
    if found["risky"] not in ("yes", "no"):
        raise ReviewError("risky must be yes or no")
    risky = found["risky"] == "yes"
    if (risky or found["kind"] == "fallback") and found["reason"] in ("", "none", "___"):
        raise ReviewError("a risky or fallback review needs a reason")

    return Review(
        commit=found["commit"],
        kind=found["kind"],
        p0=_count(found["p0"], "p0"),
        p1=_count(found["p1"], "p1"),
        risky=risky,
        reason=found["reason"],
    )


def write(review: Review, findings: str = "") -> str:
    """Return the comment to post, or raise ReviewError if the gate would refuse it."""
    text = f"""```text
{FIRST_KEY}: 1
commit: {review.commit}
kind: {review.kind}
p0: {review.p0}
p1: {review.p1}
risky: {"yes" if review.risky else "no"}
reason: {review.reason}
```
"""
    if findings:
        text += f"\n{findings}\n"
    if parse(text) != review:
        raise ReviewError("the reason must be one line, with no space around it")
    return text


def _count(value: str, key: str) -> int:
    if not re.fullmatch(r"[0-9]{1,4}", value):
        raise ReviewError(f"{key} must be a whole number")
    return int(value)
