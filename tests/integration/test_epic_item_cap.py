"""Epic fast, scoped, guaranteed CI, step 2.8: `doctrine item start` on an epic branch refuses
the item past the rule table's epic_items."""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.commands.item_commands import item_start
from doctrine.adapters.storage.project_files import Project


def epic_with_items(project: Path, count: int) -> None:
    git(project, "switch", "-q", "-c", "develop")
    git(project, "switch", "-q", "-c", "epic/speed")
    for number in range(1, count + 1):
        write(
            project,
            f"work/{number}-step-{number}.toml",
            f'id = "{number}"\ntitle = "Step {number}"\nkind = "chore"\nscope = ["docs/**"]\n',
        )
    commit_all(project, f"{count} items merged into the epic")


def test_the_epic_takes_items_up_to_its_cap(project: Path) -> None:
    limit = Project.load(project).rules.limit("epic_items")
    epic_with_items(project, limit - 1)
    assert item_start(project, "chore", "The last one", ["docs/**"]) == 0


def test_the_epic_refuses_the_item_past_its_cap(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    limit = Project.load(project).rules.limit("epic_items")
    epic_with_items(project, limit)
    assert item_start(project, "chore", "One too many", ["docs/**"]) == 1
    assert "epic/speed" in capsys.readouterr().err
