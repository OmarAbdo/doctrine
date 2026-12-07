"""A release moves main forward to develop: main has nothing develop lacks, the version goes up."""

import re

VERSION = re.compile(r"\d+(\.\d+)*")
RAISE_IT = "raise it in pyproject.toml for the release."


def version_problems(before: str | None, after: str | None) -> list[str]:
    if after is None:
        return ["pyproject.toml names no version: the release is named after it."]
    if not VERSION.fullmatch(after):
        return [f"The version {after} isn't numbers separated by dots."]
    if before is None or not VERSION.fullmatch(before):
        return []
    old, new = (tuple(int(part) for part in text.split(".")) for text in (before, after))
    if new == old:
        return [f"The version is still {after}: {RAISE_IT}"]
    if new < old:
        return [f"The version goes down from {before} to {after}: {RAISE_IT}"]
    return []


def release_problems(before: str | None, after: str | None, *, fast_forward: bool) -> list[str]:
    problems = version_problems(before, after)
    if not fast_forward:
        problems.append(
            "main has commits develop lacks: a release only moves main forward to develop."
        )
    return problems
