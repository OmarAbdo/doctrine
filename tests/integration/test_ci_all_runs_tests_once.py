"""Epic fast, scoped, guaranteed CI, item 2.3: in `doctrine ci all` the rules gate (doctrine check)
and the coverage gate each ran the whole suite. The coverage gate runs it under coverage, so the
rules gate leaves the tests to it. A release skips coverage, so there the rules gate runs them."""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.gates import all_gates
from doctrine.adapters.tools.subprocess_runner import SubprocessRunner

PASSING = "def test_passes() -> None:\n    assert True\n"


def tools_run(project: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    ran: list[str] = []
    real_run = SubprocessRunner.run

    def counting(runner: SubprocessRunner, name: str, arguments: list[str]):  # type: ignore[no-untyped-def]
        ran.append(" ".join([name, *arguments[:2]]))
        return real_run(runner, name, arguments)

    monkeypatch.setattr(SubprocessRunner, "run", counting)
    rules_only = (("rules", all_gates.GATES[0][1]), ("coverage", all_gates.GATES[3][1]))
    monkeypatch.setattr(all_gates, "GATES", rules_only)
    all_gates.all_command(project, "main")
    return ran


def test_an_item_runs_its_tests_once_under_coverage(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(project, "switch", "-q", "-c", "item/1-tested")
    write(project, "tests/unit/test_passes.py", PASSING)
    commit_all(project, "A test")
    ran = tools_run(project, monkeypatch)
    assert [run for run in ran if run.startswith("pytest")] == []
    assert [run for run in ran if run.startswith("coverage run")] == [
        "coverage run --source=src/sample_jobs"
    ]


def test_a_release_runs_its_tests_in_the_rules_gate(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(project, "switch", "-q", "-c", "develop")
    write(project, "tests/unit/test_passes.py", PASSING)
    commit_all(project, "A test")
    ran = tools_run(project, monkeypatch)
    assert len([run for run in ran if run.startswith("pytest")]) == 1
