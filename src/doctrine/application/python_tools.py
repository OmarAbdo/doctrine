"""The standard Python tools, configured from the rule table so no config file can drift from it."""

import json
from collections.abc import Iterator
from dataclasses import dataclass

from doctrine.domain.governance.contract import Service
from doctrine.domain.rules.table import RuleTable

BASE_RUFF_RULES = (
    "E",
    "F",
    "W",
    "B",
    "C90",
    "N",
    "UP",
    "SIM",
    "RET",
    "PERF",
    "PL",
    "ARG",
    "ERA",
    "PGH004",
    "RUF100",
)
BAN_RUFF_RULES = {
    "broad_catch": ("BLE", "E722", "S110"),
    "flag_arguments": ("FBT",),
    "print_statements": ("T20",),
    "missing_timeouts": ("S113",),
}


@dataclass(frozen=True)
class ToolCommand:
    name: str
    arguments: list[str]


def ruff_rules(rules: RuleTable) -> list[str]:
    selected = list(BASE_RUFF_RULES)
    for ban, codes in BAN_RUFF_RULES.items():
        if ban in rules.bans:
            selected += codes
    return selected


def ruff_settings(rules: RuleTable) -> Iterator[str]:
    settings = {
        "lint.mccabe.max-complexity": rules.limit("complexity"),
        "lint.pylint.max-args": rules.limit("parameters"),
        "lint.pylint.max-positional-args": rules.limit("parameters"),
        "lint.pylint.max-branches": rules.limit("complexity"),
        "lint.pylint.max-public-methods": rules.limit("public_methods"),
    }
    for key, value in settings.items():
        yield from ("--config", f"{key}={value}")
    yield from ("--config", f"lint.per-file-ignores={per_file_ignores(rules)}")


def per_file_ignores(rules: RuleTable) -> str:
    """Tests may use magic numbers and flags. Approved exceptions hold in the files they name."""
    ignores: dict[str, list[str]] = {"tests/**": ["PLR2004", "FBT001", "ARG"]}
    for ban, paths in rules.allowed.items():
        for path in paths:
            ignores.setdefault(path, []).extend(BAN_RUFF_RULES.get(ban, ()))
    entries = (f"{json.dumps(path)} = {json.dumps(codes)}" for path, codes in ignores.items())
    return "{" + ", ".join(entries) + "}"


def ruff_check(rules: RuleTable, paths: list[str]) -> ToolCommand:
    arguments = [
        "check",
        "--no-cache",
        "--output-format=concise",
        f"--line-length={rules.limit('line_length')}",
        f"--select={','.join(ruff_rules(rules))}",
        *ruff_settings(rules),
        *paths,
    ]
    return ToolCommand("ruff", arguments)


def pylint_check(rules: RuleTable, paths: list[str]) -> ToolCommand:
    """Only what ruff lacks: nested blocks, module length and public methods."""
    return ToolCommand(
        "pylint",
        [
            "--disable=all",
            "--enable=too-many-nested-blocks,too-many-lines,too-many-public-methods",
            f"--max-nested-blocks={rules.limit('nesting')}",
            f"--max-module-lines={rules.limit('file_lines')}",
            f"--max-public-methods={rules.limit('public_methods')}",
            "--score=n",
            *paths,
        ],
    )


QUIET = ("-q", "-p", "no:cacheprovider")


def parallel(workers: int) -> list[str]:
    """pytest-xdist's workers; with one, no worker process at all."""
    return ["-n", str(workers)] if workers > 1 else []


def coverage_settings(sources: list[str], data_file: str) -> str:
    """Coverage of the tests in every process that runs them, pytest-xdist's workers included:
    each writes a data file of its own, and `coverage combine` joins them into `data_file`."""
    lines = [
        "[run]",
        f"source = {', '.join(sources)}",
        "parallel = true",
        f"data_file = {data_file}",
    ]
    return "\n".join(lines) + "\n"


ALONE = "alone"  # the marker of a test that can't share the PC with others (a window, a port)
ALONE_MARK = f"mark.{ALONE}"


def split_runs(folders: list[str], workers: int, *, alone: bool) -> list[list[str]]:
    """The tests on their workers, then those marked alone one at a time; one run when there are
    none, or when there is one worker anyway."""
    if workers <= 1:
        return [[*QUIET, *folders]]
    parallel_run = [*QUIET, *parallel(workers), *folders]
    if not alone:
        return [parallel_run]
    return [[*parallel_run, "-m", f"not {ALONE}"], [*QUIET, "-m", ALONE, *folders]]


def tool_commands(rules: RuleTable, service: Service, *, alone: bool = False) -> list[ToolCommand]:
    paths = [service.path, service.tests]
    return [
        ruff_check(rules, paths),
        ToolCommand(
            "ruff-format",
            [
                "format",
                "--no-cache",
                f"--line-length={rules.limit('line_length')}",
                "--check",
                service.path,
            ],
        ),
        pylint_check(rules, paths),
        ToolCommand("mypy", ["--strict", "--explicit-package-bases", service.path]),
        *(
            ToolCommand("pytest", run)
            for run in split_runs([service.tests], service.test_workers, alone=alone)
        ),
    ]
