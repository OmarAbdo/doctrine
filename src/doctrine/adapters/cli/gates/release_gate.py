"""A pull request from develop is a release: it moves main forward to develop (D25). Its items
passed the item gates on their way into develop, so a release is judged on what makes it one."""

import os
import tomllib
from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.cli.gates import ci_commands
from doctrine.adapters.cli.gates.github_reviews import pull_request_branch
from doctrine.adapters.tools.git_repository import GitRepository, contains
from doctrine.domain.governance.release import release_problems

RELEASE_BRANCH = "develop"
RELEASE_LEFT_TO_ITEMS = "A release: each item passed this gate on its way into develop."


def is_release(git: GitRepository) -> bool:
    return (pull_request_branch(os.environ) or git.current_branch()) == RELEASE_BRANCH


def version_at(git: GitRepository, revision: str) -> str | None:
    text = git.file_at(revision, "pyproject.toml")
    version = tomllib.loads(text).get("project", {}).get("version") if text else None
    return str(version) if version is not None else None


def release_scope(git: GitRepository, base: str) -> int:
    after = version_at(git, "HEAD")
    problems = release_problems(version_at(git, base), after, fast_forward=contains(git, base))
    for problem in problems:
        complain(problem)
    if not problems:
        say(f"A release: main moves forward to develop as version {after}.")
    return 1 if problems else 0


def scope_command(cwd: Path, base: str) -> int:
    """`doctrine ci scope`: a release's version and fast-forward, or an item's scope and size."""
    git = GitRepository(load_project(cwd).root)
    if is_release(git):
        return release_scope(git, base)
    return ci_commands.scope_command(cwd, base)
