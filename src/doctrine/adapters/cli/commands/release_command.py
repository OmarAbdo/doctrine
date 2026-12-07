"""`doctrine release publish`: Gitea's merged main goes to GitHub with its version's tag (D25).

GitHub only receives releases, pushed as Omar. This command is the one way main reaches it from a
session; the command policy refuses a push to main by hand. It never forces: when GitHub's main
has a commit Gitea's main lacks, nothing is pushed.
"""

from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.cli.gates.release_gate import version_at
from doctrine.adapters.tools.git_repository import GitError, GitRepository, contains

GITEA, GITHUB = "origin", "github"


def published_main(git: GitRepository) -> str | None:
    """GitHub's main, or None while the repository is still empty."""
    try:
        git.git("fetch", "-q", GITHUB, "main")
    except GitError:
        return None
    return git.git("rev-parse", "FETCH_HEAD").strip()


def tag_release(git: GitRepository, tag: str, release: str) -> str:
    """Tags the release, or says why it can't: a tag names one commit for good."""
    git.git("fetch", "-q", "--tags", GITEA)
    try:
        tagged = git.git("rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}").strip()
    except GitError:
        git.git("tag", "-a", tag, "-m", f"Release {tag.removeprefix('v')}", release)
        return ""
    if tagged != release:
        return f"{tag} already names another commit: raise the version in pyproject.toml."
    return ""


def release_problem(git: GitRepository, release: str) -> tuple[str, str]:
    """(the release's tag, a reason not to publish it or "")."""
    version = version_at(git, release)
    if version is None:
        return "", "Gitea's main names no version in pyproject.toml: there is nothing to tag."
    published = published_main(git)
    if published is not None and not contains(git, published, release):
        return "", "GitHub's main has commits Gitea's main lacks: nothing was pushed."
    tag = f"v{version}"
    return tag, tag_release(git, tag, release)


def publish_command(cwd: Path) -> int:
    git = GitRepository(load_project(cwd).root)
    try:
        git.git("fetch", "-q", GITEA, "main")
        release = git.git("rev-parse", f"{GITEA}/main").strip()
        tag, problem = release_problem(git, release)
        if problem:
            complain(problem)
            return 1
        git.git("push", "-q", GITEA, f"refs/tags/{tag}")
        git.git("push", "-q", GITHUB, f"{release}:refs/heads/main", f"refs/tags/{tag}")
    except GitError as error:
        complain(f"Publishing stopped: {error}")
        return 1
    say(f"GitHub's main is now {release[:12]}, Gitea's main, tagged {tag}.")
    return 0
