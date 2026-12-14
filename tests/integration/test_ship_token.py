"""Omar's decision of 2026-12-14: `doctrine item ship` opens the pull request with Claude's own
Gitea token, the one Omar created for the `claude` user, when GITEA_TOKEN isn't set."""

from pathlib import Path

from support.projects import write

from doctrine.adapters.tools.gitea_pulls import gitea_token


def test_gitea_token_wins(tmp_path: Path) -> None:
    write(tmp_path, ".config/gitea-claude/token", "from-file\n")
    assert gitea_token({"GITEA_TOKEN": "from-env"}, tmp_path) == "from-env"


def test_without_it_claudes_token_file_is_read(tmp_path: Path) -> None:
    write(tmp_path, ".config/gitea-claude/token", "from-file\n")
    assert gitea_token({}, tmp_path) == "from-file"


def test_without_either_there_is_none(tmp_path: Path) -> None:
    assert gitea_token({}, tmp_path) == ""
