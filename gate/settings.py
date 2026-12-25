"""Read factory.toml.

A mistake in the file is an error, never a guess: a misspelt key that was
ignored could leave a risky path unprotected.
"""

import tomllib
from dataclasses import dataclass


class SettingsError(ValueError):
    """factory.toml can not be used. The message says what to fix."""


@dataclass(frozen=True)
class Settings:
    default_level: int
    risky_review: str
    local_check: str
    ci_checks: tuple[str, ...]
    max_files: int
    generated: tuple[str, ...]
    docs: tuple[str, ...]
    risky: tuple[str, ...]


def load(text: str) -> Settings:
    """Turn the text of factory.toml into settings, or raise SettingsError."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SettingsError(f"factory.toml is not valid TOML: {error}") from error

    # Left out means the stricter one, so a project has to ask for less.
    data.setdefault("risky_review", "debate")
    _keys(data, "the top level", {"version", "default_level", "risky_review", "checks", "files", "risk"})
    if type(data["version"]) is not int or data["version"] != 1:
        raise SettingsError("version must be 1")
    if type(data["default_level"]) is not int or data["default_level"] not in (1, 3):
        raise SettingsError("default_level must be 1 or 3")

    if data["risky_review"] not in ("debate", "fresh"):
        raise SettingsError('risky_review must be "debate" or "fresh"')

    checks = _table(data["checks"], "checks", {"local", "ci"})
    files = _table(data["files"], "files", {"max", "generated", "docs"})
    if type(files["max"]) is not int or files["max"] < 1:
        raise SettingsError("files.max must be a whole number above 0")

    if not isinstance(data["risk"], list) or not data["risk"]:
        raise SettingsError("add at least one [[risk]] block")
    risky: list[str] = []
    for number, block in enumerate(data["risk"], start=1):
        where = f"risk block {number}"
        area = _table(block, where, {"name", "why", "paths"})
        _text(area["name"], f"name in {where}")
        _text(area["why"], f"why in {where}")
        risky.extend(_texts(area["paths"], f"paths in {where}", needs_one=True))

    return Settings(
        default_level=data["default_level"],
        risky_review=data["risky_review"],
        local_check=_text(checks["local"], "checks.local"),
        ci_checks=_texts(checks["ci"], "checks.ci", needs_one=True),
        max_files=files["max"],
        generated=_texts(files["generated"], "files.generated"),
        docs=_texts(files["docs"], "files.docs"),
        risky=tuple(risky),
    )


def _table(value: object, where: str, expected: set[str]) -> dict:
    if not isinstance(value, dict):
        raise SettingsError(f"{where} must be a table")
    _keys(value, where, expected)
    return value


def _keys(table: dict, where: str, expected: set[str]) -> None:
    if missing := sorted(expected - table.keys()):
        raise SettingsError(f"missing from {where}: {', '.join(missing)}")
    if unknown := sorted(table.keys() - expected):
        raise SettingsError(f"unknown key in {where}: {', '.join(unknown)}")


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SettingsError(f"{where} must be text")
    if "___" in value:
        raise SettingsError(f"{where} still has a ___ to fill in")
    return value


def _texts(value: object, where: str, *, needs_one: bool = False) -> tuple[str, ...]:
    if not isinstance(value, list) or (needs_one and not value):
        raise SettingsError(f"{where} must be a list{' with at least one entry' if needs_one else ''}")
    return tuple(_text(item, f"each entry in {where}") for item in value)
