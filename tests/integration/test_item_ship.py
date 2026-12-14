"""Epic fast, scoped, guaranteed CI, step 1.5: finishing an item took four steps by hand (done,
push, a pull request, its description), and Hunter's ship.ps1 also merged. `doctrine item ship`
does the first three and never merges: it refuses a description without its four sections,
pushes the item's branch, and opens the pull request on Gitea when GITEA_TOKEN is set."""

import io
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from email.message import Message
from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.commands import check_commands, item_commands, ship_command
from doctrine.adapters.cli.commands.ship_command import item_ship
from doctrine.adapters.tools import gitea_pulls
from doctrine.adapters.tools.gitea_pulls import Forge

BODY = (
    "## What changed\n\nA note.\n\n## Why\n\nTo say it.\n\n"
    "## Proof\n\nThe check passed.\n\n## Not verified\n\nNothing.\n"
)


@dataclass(frozen=True)
class Finished:
    """An item with a passing check, committed, and a bare repository as the project's origin."""

    project: Path
    remote: Path
    branch: str

    def body(self, text: str) -> Path:
        return write(self.remote.parent, "body.md", text)

    def pushed(self) -> str:
        return git(self.remote, "branch", "--list")


@pytest.fixture(autouse=True)
def no_saved_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests decide the token themselves: Claude's real one on this PC stays out."""
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path / "home"))


@pytest.fixture
def finished(project: Path, tmp_path: Path) -> Finished:
    bare = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    git(project, "remote", "add", "origin", str(bare))
    assert item_commands.item_start(project, "chore", "A note", ["docs/**"]) == 0
    write(project, "docs/note.md", "A note.\n")
    commit_all(project, "A note")
    assert check_commands.check_command(project) == 0
    return Finished(project, bare, git(project, "branch", "--show-current").strip())


def test_a_description_without_its_sections_ships_nothing(finished: Finished) -> None:
    assert item_ship(finished.project, finished.body("Some text.\n"), "develop") == 1
    assert finished.pushed() == ""


def test_without_a_token_the_branch_is_pushed_and_the_pull_request_left_to_open(
    finished: Finished, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GITEA_TOKEN", raising=False)
    assert item_ship(finished.project, finished.body(BODY), "develop") == 0
    assert finished.branch in finished.pushed()
    assert "pull request" in capsys.readouterr().out


def test_with_a_token_the_pull_request_is_opened_against_the_base(
    finished: Finished, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[dict[str, str]] = []

    def answer(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        assert timeout > 0
        sent.append(json.loads(request.data))  # type: ignore[arg-type]
        return io.BytesIO(b'{"html_url": "https://gitea.example/o/r/pulls/7"}')

    monkeypatch.setenv("GITEA_TOKEN", "secret")
    monkeypatch.setattr(gitea_pulls.urllib.request, "urlopen", answer)
    monkeypatch.setattr(Forge, "from_remote", staticmethod(lambda _url: Forge("https://g", "o/r")))
    assert item_ship(finished.project, finished.body(BODY), "develop") == 0
    assert sent == [{"title": "A note", "head": finished.branch, "base": "develop", "body": BODY}]


def test_the_forge_is_read_from_the_remotes_url() -> None:
    forge = Forge.from_remote("https://gitea.omar-hq.com/OmarAbdo/doctrine.git")
    assert forge == Forge("https://gitea.omar-hq.com", "OmarAbdo/doctrine")
    assert Forge.from_remote("C:/repositories/origin.git") is None


def test_without_an_active_item_nothing_ships(project: Path, tmp_path: Path) -> None:
    assert item_ship(project, write(tmp_path, "body.md", BODY), "develop") == 1


def test_an_item_that_isnt_done_ships_nothing(
    finished: Finished, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`doctrine item done`'s refusals (no red run, no passing check) stop the shipping."""
    monkeypatch.setattr(ship_command, "item_done", lambda _cwd: 1)
    assert item_ship(finished.project, finished.body(BODY), "develop") == 1
    assert finished.pushed() == ""


def test_a_failed_push_opens_no_pull_request(finished: Finished) -> None:
    git(finished.project, "remote", "set-url", "origin", str(finished.remote.parent / "gone.git"))
    assert item_ship(finished.project, finished.body(BODY), "develop") == 1


def test_without_a_token_it_names_the_page_to_open_it_at(
    finished: Finished, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GITEA_TOKEN", raising=False)
    monkeypatch.setattr(Forge, "from_remote", staticmethod(lambda _url: Forge("https://g", "o/r")))
    assert item_ship(finished.project, finished.body(BODY), "develop") == 0
    assert f"https://g/o/r/compare/develop...{finished.branch}" in capsys.readouterr().out


def test_a_refusal_from_gitea_is_reported(
    finished: Finished, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def refuse(request: urllib.request.Request, timeout: float) -> io.BytesIO:
        raise urllib.error.HTTPError(
            request.full_url, 409, "Conflict", Message(), io.BytesIO(b"exists")
        )

    monkeypatch.setenv("GITEA_TOKEN", "secret")
    monkeypatch.setattr(gitea_pulls.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(Forge, "from_remote", staticmethod(lambda _url: Forge("https://g", "o/r")))
    assert item_ship(finished.project, finished.body(BODY), "develop") == 1
    assert "Gitea answered 409: exists" in capsys.readouterr().err
