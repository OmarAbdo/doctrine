"""A release pull request (develop into main) is judged as a release, not as an item (D25).

Each item already passed the item gates on its way into develop. A release carries many items at
once, so the item's size budget, coverage of changed lines and mutation testing don't apply.
"""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.gates import coverage_gate, mutation_gate, release_gate


def set_version(project: Path, version: str) -> None:
    pyproject = project / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8").replace(
        'version = "0.1.0"', f'version = "{version}"'
    )
    pyproject.write_text(text, encoding="utf-8")


def develop(project: Path) -> None:
    git(project, "switch", "-q", "-c", "develop")
    write(project, "notes/release.md", "line\n" * 500)


def test_a_release_with_a_higher_version_passes_whatever_its_size(project: Path) -> None:
    develop(project)
    set_version(project, "0.2.0")
    commit_all(project, "Two items and the version")
    assert release_gate.scope_command(project, "main") == 0


def test_a_release_without_a_higher_version_fails(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    develop(project)
    commit_all(project, "Two items")
    assert release_gate.scope_command(project, "main") == 1
    assert "The version is still 0.1.0" in capsys.readouterr().err


def test_a_release_fails_when_main_has_a_commit_develop_lacks(project: Path) -> None:
    git(project, "branch", "develop")
    write(project, "notes/hotfix.md", "on main only\n")
    commit_all(project, "Straight onto main")
    git(project, "switch", "-q", "develop")
    set_version(project, "0.2.0")
    commit_all(project, "The version")
    assert release_gate.scope_command(project, "main") == 1


def test_coverage_and_mutation_leave_a_release_to_its_items(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    develop(project)
    commit_all(project, "Two items")
    assert coverage_gate.coverage_command(project, "main") == 0
    assert mutation_gate.mutation_command(project, "main") == 0
    out = capsys.readouterr().out
    assert out.count("A release: each item passed this gate on its way into develop.") == 2
