"""Epic fast, scoped, guaranteed CI, step 2.9 (decision D30): an epic's pull request runs every
test, once. When some fail, doctrine runs just those tests on each merge into the epic, oldest
first, and names the first one where they fail: the item that broke them."""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.gates.coverage_gate import coverage_command
from doctrine.adapters.cli.gates.red_first import first_breaking_merge
from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.tools.git_repository import GitRepository

TEST = "tests/unit/test_doubling.py"
TESTS = (
    "from sample_jobs.domain.doubling import double\n\n\n"
    "def test_double() -> None:\n    assert double(2) == 4\n"
)


@pytest.fixture
def broken_epic(project: Path) -> Path:
    git(project, "switch", "-q", "-c", "epic/sums")
    write(
        project,
        "src/sample_jobs/domain/doubling.py",
        "def double(n: int) -> int:\n    return n * 2\n",
    )
    write(project, TEST, TESTS)
    commit_all(project, "Item 1: doubling")
    write(project, "docs/sums.md", "Sums.\n")
    commit_all(project, "Item 2: a note")
    write(
        project,
        "src/sample_jobs/domain/doubling.py",
        "def double(n: int) -> int:\n    return n * 3\n",
    )
    commit_all(project, "Item 3: tripling by mistake")
    write(project, "docs/more.md", "More.\n")
    commit_all(project, "Item 4: another note")
    return project


def test_the_first_merge_where_the_tests_fail_is_named(broken_epic: Path) -> None:
    project = Project.load(broken_epic)
    culprit = first_breaking_merge(
        project, GitRepository(broken_epic), "main", [f"{TEST}::test_double"]
    )
    assert culprit == "Item 3: tripling by mistake"


def test_the_epics_coverage_gate_names_it(
    broken_epic: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert coverage_command(broken_epic, "main") == 1
    assert "Item 3: tripling by mistake" in capsys.readouterr().err
