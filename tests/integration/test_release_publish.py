"""`doctrine release publish` sends Gitea's merged main to GitHub with its version's tag (D25).

GitHub only receives releases. The command is the one way main reaches it from a session: it
never forces, and it stops when GitHub's main has a commit Gitea's lacks.
"""

from pathlib import Path

import pytest
from support.projects import commit_all, git

from doctrine.adapters.cli.commands import release_command


def bare(tmp_path: Path, name: str) -> Path:
    remote = tmp_path / f"{name}.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    return remote


def release_version(project: Path, version: str) -> None:
    pyproject = project / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8").replace(
        'version = "0.1.0"', f'version = "{version}"'
    )
    pyproject.write_text(text, encoding="utf-8")
    commit_all(project, f"Release {version}")


@pytest.fixture
def remotes(project: Path, tmp_path: Path) -> tuple[Path, Path]:
    """Gitea (`origin`) and GitHub (`github`), both at the template's commit."""
    gitea, github = bare(tmp_path, "gitea"), bare(tmp_path, "github")
    git(project, "remote", "add", "origin", str(gitea))
    git(project, "remote", "add", "github", str(github))
    git(project, "push", "-q", "origin", "main")
    git(project, "push", "-q", "github", "main")
    return gitea, github


def head(remote: Path, ref: str) -> str:
    return git(remote, "rev-parse", ref).strip()


def test_a_merged_release_reaches_github_with_its_tag(
    project: Path, remotes: tuple[Path, Path]
) -> None:
    gitea, github = remotes
    release_version(project, "0.2.0")
    git(project, "push", "-q", "origin", "main")
    assert release_command.publish_command(project) == 0
    assert head(github, "main") == head(gitea, "main")
    assert head(github, "v0.2.0^{commit}") == head(gitea, "main")
    assert head(gitea, "v0.2.0^{commit}") == head(gitea, "main")


def test_publishing_twice_changes_nothing(project: Path, remotes: tuple[Path, Path]) -> None:
    release_version(project, "0.2.0")
    git(project, "push", "-q", "origin", "main")
    assert release_command.publish_command(project) == 0
    assert release_command.publish_command(project) == 0


def test_nothing_is_pushed_when_github_has_a_commit_gitea_lacks(
    project: Path, remotes: tuple[Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    _, github = remotes
    (project / "notes.md").write_text("only on GitHub\n", encoding="utf-8")
    commit_all(project, "Straight onto GitHub")
    git(project, "push", "-q", "github", "main")
    before = head(github, "main")
    git(project, "reset", "-q", "--hard", "HEAD~1")
    release_version(project, "0.2.0")
    git(project, "push", "-q", "origin", "main")
    assert release_command.publish_command(project) == 1
    assert head(github, "main") == before
    assert "GitHub's main has commits Gitea's main lacks" in capsys.readouterr().err
