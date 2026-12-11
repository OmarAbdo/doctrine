"""Git hands its pre-commit hook GIT_INDEX_FILE. When the hook had to run the check, the suite's
tests inherited it, and every test that ran git in a repository of its own wrote to the wrong
index and failed (found on 2026-12-11). The check the hook runs no longer sees git's variables,
while the hook still reads the files being committed through them."""

import os
from pathlib import Path

import pytest
from support.projects import git, write

from doctrine.adapters.cli.commands import check_commands


@pytest.fixture
def checks(project: Path, monkeypatch: pytest.MonkeyPatch) -> list[str | None]:
    """The project after a passing check; the list holds each later check's GIT_INDEX_FILE."""
    write(project, "docs/notes.md", "Checked.\n")
    assert check_commands.check_command(project) == 0
    seen: list[str | None] = []
    monkeypatch.setattr(
        check_commands,
        "check_command",
        lambda _cwd: seen.append(os.environ.get("GIT_INDEX_FILE")) or 0,
    )
    return seen


def test_the_check_the_hook_runs_does_not_see_gits_index(
    project: Path, checks: list[str | None], monkeypatch: pytest.MonkeyPatch
) -> None:
    write(project, "docs/notes.md", "Changed after the check.\n")
    git(project, "add", "-A")
    monkeypatch.setenv("GIT_INDEX_FILE", str(project / ".git" / "index"))
    assert check_commands.precommit_command(project) == 0
    assert checks == [None]


def test_the_hook_still_reads_the_files_being_committed_through_gits_index(
    project: Path, checks: list[str | None], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`git commit -a` stages into an index of its own and names it in GIT_INDEX_FILE: it holds
    exactly the checked files here, while the usual index doesn't."""
    index = tmp_path / "commit-index"
    monkeypatch.setenv("GIT_INDEX_FILE", str(index))
    git(project, "add", "-A")
    assert check_commands.precommit_command(project) == 0
    assert checks == []
