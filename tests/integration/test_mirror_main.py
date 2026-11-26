"""policy/mirror-main.ps1, run for real against two local bare repositories standing in for Gitea
and GitHub."""

import shutil
import subprocess
from pathlib import Path

import pytest
from support.projects import git

POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")
SCRIPT = Path(__file__).resolve().parents[2] / "policy" / "mirror-main.ps1"
TIMEOUT_SECONDS = 120

pytestmark = pytest.mark.skipif(POWERSHELL is None, reason="PowerShell isn't installed")


def mirror(clone: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            str(POWERSHELL),
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-Repository",
            str(clone),
        ],
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )


def commit(clone: Path, name: str) -> str:
    (clone / name).write_text(name, encoding="utf-8")
    git(clone, "add", name)
    git(clone, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", name)
    return git(clone, "rev-parse", "HEAD").strip()


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    for remote in ("gitea.git", "github.git"):
        git(tmp_path, "init", "-q", "--bare", "-b", "main", remote)
    work = tmp_path / "work"
    work.mkdir()
    git(work, "init", "-q", "-b", "main")
    git(work, "config", "user.email", "tests@example.com")
    git(work, "config", "user.name", "Doctrine Tests")
    git(work, "remote", "add", "gitea", str(tmp_path / "gitea.git"))
    git(work, "remote", "add", "origin", str(tmp_path / "github.git"))
    commit(work, "first")
    git(work, "push", "-q", "gitea", "main")
    git(work, "push", "-q", "origin", "main")
    return work


def test_githubs_main_catches_up_with_giteas(clone: Path, tmp_path: Path) -> None:
    merged = commit(clone, "merged-on-gitea")
    git(clone, "push", "-q", "gitea", "main")
    finished = mirror(clone)
    assert finished.returncode == 0, finished.stderr
    assert git(tmp_path / "github.git", "rev-parse", "main").strip() == merged


def test_a_main_that_moved_on_github_alone_is_never_overwritten(
    clone: Path, tmp_path: Path
) -> None:
    only_github = commit(clone, "only-on-github")
    git(clone, "push", "-q", "origin", "main")
    git(clone, "reset", "-q", "--hard", "HEAD~1")
    commit(clone, "only-on-gitea")
    git(clone, "push", "-q", "gitea", "main")
    finished = mirror(clone)
    assert finished.returncode != 0
    assert "fast-forward" in finished.stdout + finished.stderr
    assert git(tmp_path / "github.git", "rev-parse", "main").strip() == only_github
