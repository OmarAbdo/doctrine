"""Epic fast, scoped, guaranteed CI, step 2.4: the coverage gate runs the suite on the service's
workers and still sees the lines the tests ran in them."""

import importlib
from collections.abc import Sequence
from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.gates import coverage_gate
from doctrine.adapters.tools.plugins import doctrine_coverage
from doctrine.application.ports import ToolResult, ToolRunner

DOUBLING = "def double(number: int) -> int:\n    return number * 2\n"
TEST = (
    "from sample_jobs.domain.doubling import double\n\n\n"
    "def test_double() -> None:\n    assert double(2) == 4\n"
)


class Recording:
    """The real runner, remembering every tool call."""

    def __init__(self, runner: ToolRunner) -> None:
        self.runner, self.calls = runner, []

    def run(self, name: str, arguments: Sequence[str]) -> ToolResult:
        self.calls.append([name, *arguments])
        return self.runner.run(name, arguments)


def test_the_gate_runs_the_tests_on_workers_and_sees_what_they_ran(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # This test checks parallel runs: it switches off the one worker a run inside the tests gets.
    for name in ("DOCTRINE_PINNED", "PYTEST_XDIST_WORKER"):
        monkeypatch.delenv(name, raising=False)
    recorded: list[Recording] = []
    real = coverage_gate.runner_for

    def recording_runner(project_files):  # type: ignore[no-untyped-def]
        recorded.append(Recording(real(project_files)))
        return recorded[-1]

    monkeypatch.setattr(coverage_gate, "runner_for", recording_runner)
    git(project, "switch", "-q", "-c", "item/1-doubling")
    write(project, "src/sample_jobs/domain/doubling.py", DOUBLING)
    write(project, "tests/unit/test_doubling.py", TEST)
    commit_all(project, "Doubling with its test")
    assert coverage_gate.coverage_command(project, "main") == 0
    pytest_run = next(call for call in recorded[0].calls if "pytest" in call)
    assert pytest_run[pytest_run.index("-n") + 1] == "4"
    assert any(call[:2] == ["coverage", "combine"] for call in recorded[0].calls)


def test_without_the_gates_settings_the_plugin_measures_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Any other pytest run that loads it, a project's own included, is left alone."""
    monkeypatch.delenv("DOCTRINE_COVERAGE_SETTINGS", raising=False)
    plugin = importlib.reload(doctrine_coverage)
    assert plugin.MEASURED is None
    assert plugin.measurement() is None
    plugin.pytest_unconfigure(pytest.Config.__new__(pytest.Config))
