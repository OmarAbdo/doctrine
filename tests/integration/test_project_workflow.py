"""Epic fast, scoped, guaranteed CI, steps 1.1 and 1.7: a project's CI called doctrine's shared
workflow on GitHub, pinned to a release. Gitea's runner never starts such a call, so Hunter's and
AgencyScanner's gates never ran, and their pin stayed at v0.3.2. A project's CI is now a whole
workflow with one step, `doctrine ci all`, running the doctrine release it is pinned to; the job is
named `self`, like doctrine's own, for branch protection to require. `doctrine workflow` rewrites
it in an existing project for the installed release."""

from pathlib import Path

import pytest
from support.projects import write

from doctrine import __version__
from doctrine.adapters.cli.commands.init_command import workflow_command

WORKFLOW = ".github/workflows/doctrine.yml"


def workflow(project: Path) -> str:
    return (project / WORKFLOW).read_text(encoding="utf-8")


def test_a_new_project_runs_every_gate_in_one_step(project: Path) -> None:
    text = workflow(project)
    assert "workflow_call" not in text
    assert "project-gates.yml" not in text
    assert "python -m doctrine ci all --base" in text
    assert f"--branch v{__version__} https://github.com/OmarAbdo/doctrine.git" in text
    assert "\n  self:\n" in text


def test_it_keeps_the_pinned_tools_on_gitea(project: Path) -> None:
    text = workflow(project)
    assert "doctrine-ci/tools-" in text
    assert "PYTHONPATH=" in text


def test_doctrine_workflow_rewrites_an_old_projects_ci(project: Path) -> None:
    write(project, WORKFLOW, "uses: OmarAbdo/doctrine/.github/workflows/project-gates.yml@v0.3.2\n")
    assert workflow_command(project) == 0
    assert "python -m doctrine ci all --base" in workflow(project)
    assert f"v{__version__}" in workflow(project)


def test_outside_a_project_it_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert workflow_command(tmp_path) == 1
    assert not (tmp_path / WORKFLOW).exists()
    assert "doctrine init" in capsys.readouterr().err


def test_the_rewritten_file_has_lf_line_endings(project: Path) -> None:
    """Found on 2026-12-14 in AgencyScanner: on Windows it was written with CRLF, which git warned
    about; every text file is stored with LF (D20)."""
    assert workflow_command(project) == 0
    assert b"\r\n" not in (project / WORKFLOW).read_bytes()
