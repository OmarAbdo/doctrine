"""Epic fast, scoped, guaranteed CI, item 2.1: `doctrine check` by hand, then the pre-commit hook
ran the whole suite again on the same files. A passing check now remembers the tree it judged, and
`doctrine precommit` (what the hook runs) skips the check when the commit holds exactly that."""

from pathlib import Path

import pytest
from support.projects import git, write

from doctrine.adapters.cli.commands import check_commands
from doctrine.adapters.cli.commands.init_command import PRE_COMMIT
from doctrine.adapters.tools.git_repository import GitRepository, working_tree_id


@pytest.fixture
def checked(project: Path, monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """The project after a passing check; the list collects every later check."""
    write(project, "docs/notes.md", "Checked.\n")
    assert check_commands.check_command(project) == 0
    ran: list[Path] = []
    monkeypatch.setattr(check_commands, "check_command", lambda cwd: ran.append(cwd) or 0)
    return ran


def test_the_hook_runs_doctrine_precommit() -> None:
    assert "exec doctrine precommit" in PRE_COMMIT


def test_a_commit_of_exactly_the_checked_files_skips_the_check(
    project: Path, checked: list[Path], capsys: pytest.CaptureFixture[str]
) -> None:
    git(project, "add", "-A")
    assert check_commands.precommit_command(project) == 0
    assert checked == []
    assert "not running it again" in capsys.readouterr().out


def test_a_file_changed_after_the_check_runs_it_again(project: Path, checked: list[Path]) -> None:
    write(project, "docs/notes.md", "Changed after the check.\n")
    git(project, "add", "-A")
    assert check_commands.precommit_command(project) == 0
    assert checked == [project]


def test_the_working_tree_id_is_the_tree_a_commit_of_everything_would_store(
    project: Path,
) -> None:
    write(project, "docs/new.md", "Untracked so far.\n")
    before = working_tree_id(GitRepository(project))
    git(project, "add", "-A")
    assert before == GitRepository(project).git("write-tree").strip()
