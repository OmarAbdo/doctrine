"""`doctrine ci merge` against a fake Gitea: in auto mode an item's pull request is merged once its
gates passed; in approval mode nothing is."""

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from doctrine.adapters.cli.gates.merge_gate import merge_command

HEAD = "a1b2c3d4"


class FakeGitea(BaseHTTPRequestHandler):
    calls: ClassVar[list[dict[str, str]]] = []
    answer: ClassVar[tuple[int, str]] = (200, "")

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8")
        auth = self.headers.get("Authorization", "")
        FakeGitea.calls.append({"path": self.path, "body": body, "auth": auth})
        status, message = FakeGitea.answer
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps({"message": message}).encode("utf-8") if message else b"")

    def log_message(self, *details: object) -> None:
        """Quiet."""


@pytest.fixture
def gitea(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    FakeGitea.calls, FakeGitea.answer = [], (200, "")
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGitea)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    event = tmp_path / "event.json"
    request = {"number": 12, "head": {"sha": HEAD, "ref": "item/7-search"}}
    event.write_text(json.dumps({"pull_request": request}), encoding="utf-8")
    url = f"http://127.0.0.1:{server.server_address[1]}"
    for name, value in {
        "GITEA_ACTIONS": "true",
        "GITHUB_SERVER_URL": url,
        "GITHUB_REPOSITORY": "OmarAbdo/jobs",
        "GITHUB_TOKEN": "run-token",
        "GITHUB_EVENT_PATH": str(event),
    }.items():
        monkeypatch.setenv(name, value)
    yield url
    server.shutdown()
    server.server_close()


def auto(project: Path) -> None:
    contract = project / "doctrine.toml"
    text = contract.read_text(encoding="utf-8")
    contract.write_text(text + '\n[merge]\nmode = "auto"\n', encoding="utf-8")


@pytest.mark.usefixtures("gitea")
def test_in_auto_the_item_is_squash_merged_at_the_commit_its_gates_passed_on(
    project: Path,
) -> None:
    auto(project)
    assert merge_command(project) == 0
    [call] = FakeGitea.calls
    assert call["path"] == "/api/v1/repos/OmarAbdo/jobs/pulls/12/merge"
    assert call["auth"] == "token run-token"
    body = json.loads(call["body"])
    assert body["Do"] == "squash"
    assert body["head_commit_id"] == HEAD


@pytest.mark.usefixtures("gitea")
def test_in_approval_nothing_is_merged(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert merge_command(project) == 0
    assert FakeGitea.calls == []
    assert "approver" in capsys.readouterr().out


@pytest.mark.usefixtures("gitea")
def test_a_merge_gitea_refuses_fails_with_gitea_s_reason(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    auto(project)
    FakeGitea.answer = (405, "Not enough approvals")
    assert merge_command(project) == 1
    assert "Not enough approvals" in capsys.readouterr().err


@pytest.mark.usefixtures("gitea")
def test_off_gitea_the_github_merge_workflow_merges(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    auto(project)
    monkeypatch.delenv("GITEA_ACTIONS")
    assert merge_command(project) == 0
    assert FakeGitea.calls == []
