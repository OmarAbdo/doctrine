"""Epic fast, scoped, guaranteed CI, step 2.6 (decision D30), undone on 2026-12-14: the coverage
gate ran only the tests a testmon record called affected, and a record made on the item's own code
left the changed lines untested. The gate runs every test, with or without a record."""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.commands import check_commands
from doctrine.adapters.cli.gates.coverage_gate import coverage_command
from doctrine.adapters.storage.project_files import Project

DOUBLING = "def double(number: int) -> int:\n    return number * 2\n"
CHANGED = "def double(number: int) -> int:\n    return number + number\n"
TESTS = {
    "tests/unit/test_doubling.py": (
        "from sample_jobs.domain.doubling import double\n\n\n"
        "def test_double() -> None:\n    assert double(2) == 4\n"
    ),
    "tests/unit/test_other.py": (
        "from pathlib import Path\n\n\n"
        "def test_other() -> None:\n"
        '    with (Path(__file__).parent / "other.txt").open("a", encoding="utf-8") as runs:\n'
        '        runs.write("ran\\n")\n'
    ),
}


def runs_of_other(project: Path) -> int:
    counted = project / "tests" / "unit" / "other.txt"
    return len(counted.read_text(encoding="utf-8").splitlines()) if counted.exists() else 0


@pytest.fixture
def recorded(project: Path) -> Path:
    """The base with its tests run once, so the testmon record knows what each test runs."""
    write(project, "src/sample_jobs/domain/doubling.py", DOUBLING)
    for path, text in TESTS.items():
        write(project, path, text)
    commit_all(project, "Doubling and another test")
    assert check_commands.check_command(project) == 0
    return project


def test_a_record_of_the_changed_code_still_runs_its_tests(recorded: Path) -> None:
    """Found on 2026-12-14: with a testmon record made on the item's own code (any check after the
    change makes one), the gate deselected the tests that run the changed lines and judged them
    untested, 0%. Diff coverage needs those tests whatever the record says, so the gate runs every
    test; selection stays in local checks (D30)."""
    git(recorded, "switch", "-q", "-c", "item/1-doubling")
    write(recorded, "src/sample_jobs/domain/doubling.py", CHANGED)
    commit_all(recorded, "Doubling by addition")
    assert check_commands.check_command(recorded) == 0
    before = runs_of_other(recorded)
    assert coverage_command(recorded, "main") == 0
    assert runs_of_other(recorded) == before + 1


def test_an_epics_ci_runs_every_test(recorded: Path) -> None:
    git(recorded, "switch", "-q", "-c", "epic/sums")
    write(recorded, "src/sample_jobs/domain/doubling.py", CHANGED)
    commit_all(recorded, "Doubling by addition")
    before = runs_of_other(recorded)
    assert coverage_command(recorded, "main") == 0
    assert runs_of_other(recorded) == before + 1


def test_doctrines_ci_keeps_mains_record_and_hands_it_to_the_items() -> None:
    """Read as text: no YAML parser among the pinned tools."""
    workflow = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "self.yml"
    text = workflow.read_text(encoding="utf-8")
    assert 'doctrine-ci/testmon/doctrine" .testmondata' in text
    assert "python -m doctrine check --full" in text
    assert 'cp .testmondata "$kept/doctrine"' in text


def test_an_outer_measurements_hook_doesnt_reach_the_tools(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Found on 2026-12-14: testmon sets COVERAGE_PROCESS_START in the tests it records, so a test
    that ran the coverage gate got the gate's processes measured by testmon's coverage, and the
    gate's own saw nothing."""
    monkeypatch.setenv("COVERAGE_PROCESS_START", str(project / "elsewhere.rc"))
    assert (
        "COVERAGE_PROCESS_START"
        not in check_commands.runner_for(Project.load(project)).environment()
    )
