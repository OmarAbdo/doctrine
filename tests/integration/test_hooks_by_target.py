"""Omar's decision 5 (2026-12-10): outside a doctrine project nothing is judged, so apps like
Hunter call Claude freely; but a file tool is judged by the project of the file it writes, so a
session started outside a project can't change one without its rules."""

import io
import json
from pathlib import Path

import pytest

from doctrine.adapters.claude import hooks


def pre_tool_use(
    event: dict[str, object], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> str:
    stream = io.TextIOWrapper(io.BytesIO(json.dumps(event).encode("utf-8")), encoding="utf-8")
    monkeypatch.setattr("sys.stdin", stream)
    hooks.run_hook("pre-tool-use")
    return capsys.readouterr().out


def write_event(cwd: Path, target: Path) -> dict[str, object]:
    return {"cwd": str(cwd), "tool_name": "Write", "tool_input": {"file_path": str(target)}}


def test_a_session_outside_a_project_cannot_write_into_one_without_an_item(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    target = project / "src" / "sample_jobs" / "domain" / "rate.py"
    out = pre_tool_use(write_event(outside, target), monkeypatch, capsys)
    assert json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_outside_any_project_files_and_tools_are_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pre_tool_use(write_event(tmp_path, tmp_path / "notes.md"), monkeypatch, capsys) == ""
    unknown = {"cwd": str(tmp_path), "tool_name": "mcp__mail__send", "tool_input": {}}
    assert pre_tool_use(unknown, monkeypatch, capsys) == ""
    shell = {"cwd": str(tmp_path), "tool_name": "Bash", "tool_input": {"command": "git push -f"}}
    assert pre_tool_use(shell, monkeypatch, capsys) == ""
