"""Match file paths against the patterns in factory.toml.

`*` matches inside one folder, `**` matches across folders and `?` matches
one character. Capital letters matter. Paths use `/`, as GitHub sends them.
"""

import re
from collections.abc import Iterable


def matches(path: str, pattern: str) -> bool:
    """Say whether the whole path fits the pattern."""
    expression = ""
    rest = pattern
    while rest:
        if rest.startswith("**/"):
            expression, rest = expression + "(?:.*/)?", rest[3:]
        elif rest.startswith("**"):
            expression, rest = expression + ".*", rest[2:]
        elif rest[0] == "*":
            expression, rest = expression + "[^/]*", rest[1:]
        elif rest[0] == "?":
            expression, rest = expression + "[^/]", rest[1:]
        else:
            expression, rest = expression + re.escape(rest[0]), rest[1:]
    return re.fullmatch(expression, path, re.DOTALL) is not None


def matches_any(path: str, patterns: Iterable[str]) -> bool:
    """Say whether the path fits at least one of the patterns."""
    return any(matches(path, pattern) for pattern in patterns)
# Trial line, never merged.
# Second trial line.
