"""Runs the standard tools as subprocesses of the Python doctrine itself runs on."""

import os
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from doctrine.adapters.tools.data_reads import stale_tests
from doctrine.application.ports import ToolResult, ToolRunner
from doctrine.domain.rules.table import RuleTable

MODULES = {
    "ruff": "ruff",
    "ruff-format": "ruff",
    "pylint": "pylint",
    "mypy": "mypy",
    "pytest": "pytest",
    "coverage": "coverage",
    "diff-cover": "diff_cover.diff_cover_tool",
}
TIMEOUT_SECONDS = 900  # the other tools' cap; a test run is limited per test instead
TEST_TOOLS = frozenset({"pytest", "coverage"})
PLUGIN = "doctrine_test_limits"
CORES_PLUGIN = "doctrine_cores"  # one CPU core per test process
OUTER_HOOKS = frozenset({"COVERAGE_PROCESS_START"})  # never passed on to a tool doctrine runs
PINNED = "DOCTRINE_PINNED"  # set in a process doctrine_cores pinned, and in all it starts
PLUGINS = Path(__file__).resolve().parent / "plugins"


@dataclass(frozen=True)
class TimeLimits:
    """Seconds one test may take, by its kind. A whole run has no limit: a growing suite is what a
    healthy project has, and a hung test still fails at its own limit."""

    unit: int
    integration: int

    @classmethod
    def from_rules(cls, rules: RuleTable) -> "TimeLimits":
        return cls(rules.limit("unit_test_seconds"), rules.limit("integration_test_seconds"))

    def pytest_options(self) -> str:
        return (
            f"-p {PLUGIN} -o unit_test_seconds={self.unit} "
            f"-o integration_test_seconds={self.integration}"
        )


def cores_for_tests() -> dict[str, str]:
    """The cores this run's test processes may use, one each (the doctrine_cores plugin): every
    other logical core, so each worker has a physical core of its own on a CPU with two threads per
    core. CI takes the odd ones and a run on the PC the even ones, so the two don't share. A run
    started inside a test keeps the core it inherited."""
    if PINNED in os.environ:
        return {}
    total = os.cpu_count() or 1
    first = 1 if os.environ.get("CI") == "true" and total > 1 else 0
    return {"DOCTRINE_CORES": ",".join(str(core) for core in range(first, total, 2))}


class SubprocessRunner:
    """Runs tools in `root` with `import_roots` on the import path, on `python` (doctrine's own
    unless the project has an environment of its own), each test within its time limit."""

    def __init__(
        self,
        root: Path,
        import_roots: Sequence[Path],
        python: str = sys.executable,
        limits: TimeLimits | None = None,
    ) -> None:
        self.root, self.import_roots, self.python = root, import_roots, python
        self.limits = limits

    def environment(self) -> dict[str, str]:
        paths = [str(path) for path in self.import_roots]
        limits = "" if self.limits is None else self.limits.pytest_options()
        # An outer measurement's subprocess hook (testmon sets it in the tests it records) would
        # start its coverage in every tool doctrine runs, before the coverage gate's own: the gate
        # then saw no data (found 2026-12-14).
        inherited = {name: value for name, value in os.environ.items() if name not in OUTER_HOOKS}
        return {
            **inherited,
            **cores_for_tests(),
            "PYTEST_ADDOPTS": f"{limits} -p {CORES_PLUGIN}".strip(),
            "PYTHON_CPU_COUNT": "1",
            "PYTHONPATH": os.pathsep.join([*paths, str(PLUGINS)]),
            "MYPYPATH": os.pathsep.join(paths),
            "PYTHONIOENCODING": "utf-8",
        }

    def run(self, name: str, arguments: Sequence[str]) -> ToolResult:
        command = [self.python, "-m", MODULES[name], *arguments]
        try:
            finished = subprocess.run(
                command,
                cwd=self.root,
                env=self.environment(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=None if name in TEST_TOOLS else TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(
                name=name, passed=False, output=f"{name} ran over {TIMEOUT_SECONDS} s"
            )
        output = (finished.stdout + finished.stderr).strip()
        return ToolResult(
            name=name, passed=finished.returncode == 0, output=output, exit_code=finished.returncode
        )


@dataclass(frozen=True)
class LeavingOut:
    """A runner that skips the tools another step runs anyway (pytest under the coverage gate)."""

    runner: ToolRunner
    left_out: frozenset[str]

    def run(self, name: str, arguments: Sequence[str]) -> ToolResult:
        if name in self.left_out:
            return ToolResult(name=name, passed=True, output=f"{name} left to another gate")
        return self.runner.run(name, arguments)


# pytest-testmon records the code each test ran. "affected" runs only the tests whose code
# changed since; "full" runs them all and records them afresh (decision D30).
SELECTIONS = {"affected": "--testmon", "full": "--testmon-noselect"}
READS = ("-p", "doctrine_reads")  # the plugin that records the files each test reads
QUIET_RUN = ("-q", "-p", "no:cacheprovider")


@dataclass(frozen=True)
class Selecting:
    """A runner whose pytest runs select the tests through pytest-testmon's record. Given the
    project's root, it also records the files each test reads, and reruns the tests whose files
    changed since (step 2.5)."""

    runner: ToolRunner
    selection: str = "affected"
    root: Path | None = None

    def run(self, name: str, arguments: Sequence[str]) -> ToolResult:
        if name != "pytest":
            return self.runner.run(name, arguments)
        if self.root is None:
            return self.runner.run(name, [*arguments, SELECTIONS[self.selection]])
        stale = [test for test in stale_tests(self.root) if self.selection == "affected"]
        stale = [test for test in stale if (self.root / test.split("::")[0]).is_file()]
        first = self.runner.run(name, [*arguments, *READS, SELECTIONS[self.selection]])
        if not stale:
            return first
        again = self.runner.run(name, [*QUIET_RUN, *stale, *READS, SELECTIONS["full"]])
        return ToolResult(
            name=name,
            passed=first.passed and again.passed,
            output=f"{first.output}\n{again.output}",
            exit_code=first.exit_code or again.exit_code,
        )
