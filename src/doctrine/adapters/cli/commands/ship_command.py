"""`doctrine item ship`: the item done, its branch pushed, its pull request opened. Never merged:
merging is CI's or the approver's."""

import os
from pathlib import Path

from doctrine.adapters.cli.commands.item_commands import item_done
from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.storage.state_store import StateStore
from doctrine.adapters.tools.git_repository import GitError, GitRepository
from doctrine.adapters.tools.gitea_pulls import Forge, ForgeError, PullRequest, gitea_token
from doctrine.domain.governance.description import description_problems


def item_ship(cwd: Path, body_file: Path, base: str) -> int:
    project = load_project(cwd)
    item_id = StateStore(project.root).active_item()
    item = project.work_item(item_id) if item_id else None
    if item is None:
        complain("No active item to ship.")
        return 1
    body = body_file.read_text(encoding="utf-8")
    problems = description_problems(body)
    if problems:
        complain(f"The description isn't ready: {'; '.join(problems)}.")
        return 1
    if item_done(cwd) != 0:
        return 1
    git = GitRepository(project.root)
    try:
        git.git("push", "-u", "origin", item.branch)
    except GitError as error:
        complain(f"The push failed: {error}")
        return 1
    return open_pull_request(git, PullRequest(item.title, item.branch, base, body))


def open_pull_request(git: GitRepository, pull: PullRequest) -> int:
    """With a Gitea token and an https origin, on Gitea; otherwise the page to open it by hand."""
    forge = Forge.from_remote(git.git("remote", "get-url", "origin"))
    token = gitea_token(os.environ, Path.home())
    if forge is None or not token:
        where = forge.compare_url(pull.base, pull.head) if forge else "the forge"
        say(f"Pushed {pull.head}. Open its pull request into {pull.base} at {where}.")
        return 0
    try:
        say(f"Pull request opened: {forge.open_pull_request(token, pull)}")
    except ForgeError as error:
        complain(f"The pull request wasn't opened: {error}")
        return 1
    return 0
