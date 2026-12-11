from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.gates import ci_commands


def on_branch(project: Path, branch: str) -> None:
    git(project, "switch", "-q", "-c", branch)
    write(project, "docs/search.md", "Search by city.\n")
    commit_all(project, "Gather the search items")


def test_an_epic_passes_the_scope_gate_because_its_items_were_judged_one_by_one(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    on_branch(project, "epic/search")
    assert ci_commands.scope_command(project, "main") == 0
    assert "epic" in capsys.readouterr().out


def test_a_branch_that_is_neither_an_item_nor_an_epic_is_refused(project: Path) -> None:
    on_branch(project, "feature/search")
    assert ci_commands.scope_command(project, "main") == 1
