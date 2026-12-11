"""`doctrine ci merge`: in a project whose merge mode is auto, CI merges an item's pull request
once every gate passed on its commit. It runs as its own job after the gates, so the required
check has already passed when Gitea is asked to merge."""

import json
import os
import urllib.error
import urllib.request
from collections.abc import Mapping
from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.cli.gates.github_reviews import pull_request, pull_request_branch
from doctrine.domain.governance.merging import merge_refusal

TIMEOUT_SECONDS = 60


def gitea_merge(environment: Mapping[str, str], number: int, head: str) -> str | None:
    """Squash-merges the pull request at exactly this commit; Gitea's reason when it refuses."""
    server = environment.get("GITHUB_SERVER_URL", "").rstrip("/")
    repository = environment.get("GITHUB_REPOSITORY", "")
    token = environment.get("GITHUB_TOKEN") or environment.get("GH_TOKEN", "")
    body = {"Do": "squash", "head_commit_id": head, "delete_branch_after_merge": True}
    request = urllib.request.Request(
        f"{server}/api/v1/repos/{repository}/pulls/{number}/merge",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"token {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
            return None
    except urllib.error.HTTPError as error:
        answer = error.read().decode("utf-8", errors="replace")
        return f"Gitea answered {error.code}: {answer.strip() or error.reason}"


def merge_command(cwd: Path) -> int:
    environment = os.environ
    mode = load_project(cwd).contract.merge_mode
    reason = merge_refusal(mode, pull_request_branch(environment))
    request = pull_request(environment)
    if reason is not None or request is None:
        say(reason or "Not a pull request: nothing to merge.")
        return 0
    if environment.get("GITEA_ACTIONS") != "true":
        say("On GitHub the merge workflow merges items.")
        return 0
    refusal = gitea_merge(environment, *request)
    if refusal is not None:
        complain(f"The merge was refused. {refusal}")
        complain("In auto mode the branch rule may require the check, not an approval.")
        return 1
    say(f"Merged pull request #{request[0]}: every gate passed on {request[1][:12]}.")
    return 0
