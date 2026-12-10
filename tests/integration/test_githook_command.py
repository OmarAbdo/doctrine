from pathlib import Path

import pytest

from doctrine.adapters.cli.main import main


def test_githook_puts_back_the_pre_commit_hook_of_an_existing_project(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    hook = project / ".git" / "hooks" / "pre-commit"
    hook.unlink()
    monkeypatch.chdir(project / "src")
    assert main(["githook"]) == 0
    assert "doctrine check" in hook.read_text(encoding="utf-8")


def test_githook_outside_a_project_says_how_to_start_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["githook"]) == 1
