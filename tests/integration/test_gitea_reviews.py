import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from doctrine.adapters.cli.gates import github_reviews

REVIEWS = [
    {"state": "APPROVED", "user": {"login": "claude"}, "commit_id": "abc"},
    {"state": "APPROVED", "user": {"login": "OmarAbdo"}, "commit_id": "abc"},
]
ASKED: list[tuple[str, str]] = []


class FakeGitea(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        ASKED.append((self.path, self.headers.get("Authorization", "")))
        body = json.dumps(REVIEWS).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Quiet: the test reads what was asked from ASKED."""


@pytest.fixture
def gitea() -> Iterator[str]:
    server = HTTPServer(("127.0.0.1", 0), FakeGitea)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_on_gitea_the_approvers_review_is_read_from_giteas_api(gitea: str, tmp_path: Path) -> None:
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 21, "head": {"sha": "abc"}}}))
    environment = {
        "GITEA_ACTIONS": "true",
        "GITHUB_SERVER_URL": gitea,
        "GITHUB_REPOSITORY": "OmarAbdo/doctrine",
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_TOKEN": "secret",
    }
    assert github_reviews.owner_approved(environment, "OmarAbdo")
    assert ASKED[-1] == ("/api/v1/repos/OmarAbdo/doctrine/pulls/21/reviews", "token secret")
