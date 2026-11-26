"""Whether the approver approved the pull request's current commit, asked from GitHub or Gitea
in CI."""

import json
import subprocess
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from typing import Any

TIMEOUT_SECONDS = 60


def pull_request(environment: Mapping[str, str]) -> tuple[int, str] | None:
    """(number, head commit) of the pull request this CI run is for, or None outside one."""
    event_path = environment.get("GITHUB_EVENT_PATH")
    if not event_path or not Path(event_path).exists():
        return None
    event = json.loads(Path(event_path).read_text(encoding="utf-8"))
    request = event.get("pull_request")
    return (int(request["number"]), str(request["head"]["sha"])) if request else None


def pull_request_branch(environment: Mapping[str, str]) -> str:
    """The pull request's own branch from the event, which every pull request event carries
    (GITHUB_HEAD_REF is empty when an approval starts the run)."""
    event_path = environment.get("GITHUB_EVENT_PATH")
    if not event_path or not Path(event_path).exists():
        return ""
    request = json.loads(Path(event_path).read_text(encoding="utf-8")).get("pull_request") or {}
    return str(request.get("head", {}).get("ref", ""))


def reviews(repository: str, number: int) -> list[dict[str, Any]]:
    finished = subprocess.run(
        ["gh", "api", f"repos/{repository}/pulls/{number}/reviews", "--paginate"],
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    return json.loads(finished.stdout) if finished.returncode == 0 and finished.stdout else []


def gitea_reviews(environment: Mapping[str, str], repository: str, number: int) -> list[Any]:
    """Gitea Actions fills GitHub's variables and event file; only the reviews come from Gitea's
    own API, which answers in GitHub's shape."""
    server = environment.get("GITHUB_SERVER_URL", "").rstrip("/")
    token = environment.get("GITHUB_TOKEN") or environment.get("GH_TOKEN", "")
    request = urllib.request.Request(
        f"{server}/api/v1/repos/{repository}/pulls/{number}/reviews",
        headers={"Authorization": f"token {token}", "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        answer = json.loads(response.read() or b"[]")
    return answer if isinstance(answer, list) else []


def forge_reviews(environment: Mapping[str, str], repository: str, number: int) -> list[Any]:
    if environment.get("GITEA_ACTIONS") == "true":
        return gitea_reviews(environment, repository, number)
    return reviews(repository, number)


def owner_approved(environment: Mapping[str, str], approver: str) -> bool:
    request = pull_request(environment)
    repository = environment.get("GITHUB_REPOSITORY", "")
    if request is None or not repository or not approver:
        return False
    number, head = request
    return any(
        review.get("state") == "APPROVED"
        and str((review.get("user") or {}).get("login", "")).lower() == approver.lower()
        and review.get("commit_id") == head
        for review in forge_reviews(environment, repository, number)
    )
