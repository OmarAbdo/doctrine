"""Pull requests on Gitea: the repository behind a remote's URL, and opening one there."""

import json
import re
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

TIMEOUT_SECONDS = 60
REMOTE = re.compile(r"^(https?://[^/]+)/([^/]+/[^/]+?)(?:\.git)?/?$")


class ForgeError(RuntimeError):
    pass


def gitea_token(environment: Mapping[str, str], home: Path) -> str:
    """GITEA_TOKEN, else the token Omar created for Claude's Gitea user, else none. Never shown."""
    if environment.get("GITEA_TOKEN"):
        return environment["GITEA_TOKEN"]
    saved = home / ".config" / "gitea-claude" / "token"
    return saved.read_text(encoding="utf-8").strip() if saved.is_file() else ""


@dataclass(frozen=True)
class PullRequest:
    title: str
    head: str
    base: str
    body: str


@dataclass(frozen=True)
class Forge:
    server: str
    repository: str

    @staticmethod
    def from_remote(url: str) -> "Forge | None":
        """The forge an https remote points at; None for a path or an ssh remote."""
        match = REMOTE.match(url.strip())
        return Forge(match.group(1), match.group(2)) if match else None

    def compare_url(self, base: str, head: str) -> str:
        """The page where a person opens the pull request by hand."""
        return f"{self.server}/{self.repository}/compare/{base}...{head}"

    def open_pull_request(self, token: str, pull: PullRequest) -> str:
        """Opens it and returns its page; never merges."""
        fields = {"title": pull.title, "head": pull.head, "base": pull.base, "body": pull.body}
        request = urllib.request.Request(
            f"{self.server}/api/v1/repos/{self.repository}/pulls",
            data=json.dumps(fields).encode("utf-8"),
            headers={"Authorization": f"token {token}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as answer:
                return str(json.loads(answer.read())["html_url"])
        except urllib.error.HTTPError as error:
            reason = error.read().decode("utf-8", errors="replace").strip() or error.reason
            raise ForgeError(f"Gitea answered {error.code}: {reason}") from error
