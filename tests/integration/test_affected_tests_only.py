"""Epic fast, scoped, guaranteed CI, step 2.5 (decision D30): every check and every `doctrine test`
ran the tests whatever had changed. pytest-testmon now records the code each test ran, and they
run only the tests whose code changed since; `--full` runs them all and records them afresh. A
release's rules gate always runs them all."""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.commands import check_commands
from doctrine.adapters.cli.gates import all_gates
from doctrine.adapters.storage.evidence_log import EvidenceLog
from doctrine.adapters.tools.subprocess_runner import SubprocessRunner

TEST_FILE = "tests/unit/test_counts.py"
COUNTING = (
    "from pathlib import Path\n\n\n"
    "def test_counts() -> None:\n"
    '    with (Path(__file__).parent / "runs.txt").open("a", encoding="utf-8") as runs:\n'
    '        runs.write("ran\\n")\n'
)


def runs(project: Path) -> int:
    """How often the counting test ran."""
    counted = project / "tests" / "unit" / "runs.txt"
    return len(counted.read_text(encoding="utf-8").splitlines()) if counted.exists() else 0


@pytest.fixture
def pytest_arguments(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Every pytest run's arguments, the runs themselves real."""
    calls: list[list[str]] = []
    real_run = SubprocessRunner.run

    def recording(runner: SubprocessRunner, name: str, arguments: list[str]):  # type: ignore[no-untyped-def]
        if name == "pytest":
            calls.append(list(arguments))
        return real_run(runner, name, arguments)

    monkeypatch.setattr(SubprocessRunner, "run", recording)
    return calls


def test_a_second_check_on_unchanged_code_runs_no_test_again(
    project: Path, pytest_arguments: list[list[str]]
) -> None:
    write(project, TEST_FILE, COUNTING)
    assert check_commands.check_command(project) == 0
    assert check_commands.check_command(project) == 0
    assert runs(project) == 1
    assert all("--testmon" in arguments for arguments in pytest_arguments)
    assert "affected tests" in EvidenceLog(project).entries()[-1].detail


def test_full_runs_every_test_again(project: Path, pytest_arguments: list[list[str]]) -> None:
    write(project, TEST_FILE, COUNTING)
    assert check_commands.check_command(project) == 0
    assert check_commands.check_command(project, selection="full") == 0
    assert runs(project) == 2
    assert "--testmon-noselect" in pytest_arguments[-1]
    assert "all tests" in EvidenceLog(project).entries()[-1].detail


def test_a_test_run_with_nothing_left_to_run_is_green(project: Path) -> None:
    """A green test whose code hasn't changed doesn't run again: nothing failed."""
    write(project, TEST_FILE, COUNTING)
    assert check_commands.test_command(project, [TEST_FILE]) == 0
    assert check_commands.test_command(project, [TEST_FILE]) == 0
    assert runs(project) == 1
    assert EvidenceLog(project).entries()[-1].outcome == "green"


def test_doctrine_test_full_runs_every_test(project: Path) -> None:
    write(project, TEST_FILE, COUNTING)
    assert check_commands.test_command(project, [TEST_FILE]) == 0
    assert check_commands.test_command(project, [], selection="full") == 0
    assert runs(project) == 2
    assert "all tests" in EvidenceLog(project).entries()[-1].detail


def test_a_release_runs_every_test_in_its_rules_gate(
    project: Path, pytest_arguments: list[list[str]]
) -> None:
    git(project, "switch", "-q", "-c", "develop")
    write(project, TEST_FILE, COUNTING)
    commit_all(project, "A test")
    assert all_gates.rules_gate(project, "main") == 0
    assert "--testmon-noselect" in pytest_arguments[-1]
