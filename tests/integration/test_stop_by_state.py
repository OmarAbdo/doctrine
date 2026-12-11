"""Epic fast, scoped, guaranteed CI, item 4.1 (Omar's decision 6): the Stop hook looked for twelve
English words of success, so "اشتغل وكله تمام" over unchecked changes ended the turn. It now judges
the project's state only: unchecked changes send Claude back once, whatever the message says."""

import io
import json
from pathlib import Path

import pytest

from doctrine.adapters.claude import hooks, stop_gate
from doctrine.adapters.storage.evidence_log import EvidenceLog
from doctrine.adapters.storage.state_store import StateStore

ARABIC_CLAIM = "اشتغل وكله تمام"


def stop(
    event: dict[str, object], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> str:
    stream = io.TextIOWrapper(io.BytesIO(json.dumps(event).encode("utf-8")), encoding="utf-8")
    monkeypatch.setattr("sys.stdin", stream)
    hooks.run_hook("stop")
    return capsys.readouterr().out


def test_unchecked_changes_send_claude_back_whatever_the_language(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    StateStore(project).update(unchecked=True)
    out = stop({"cwd": str(project), "last_assistant_message": ARABIC_CLAIM}, monkeypatch, capsys)
    assert json.loads(out)["decision"] == "block"
    assert "doctrine check" in json.loads(out)["reason"]


def test_after_one_return_the_turn_may_end_and_that_is_recorded(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    StateStore(project).update(unchecked=True)
    event = {
        "cwd": str(project),
        "last_assistant_message": "Not verified: the query.",
        "stop_hook_active": True,
    }
    assert stop(event, monkeypatch, capsys) == ""
    assert EvidenceLog(project).entries()[-1].outcome == "overridden"


def test_checked_changes_end_the_turn_at_once(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    StateStore(project).update(unchecked=False)
    assert stop({"cwd": str(project), "last_assistant_message": "Done."}, monkeypatch, capsys) == ""


def test_outside_a_project_the_turn_always_ends(tmp_path: Path) -> None:
    assert stop_gate.stop_refusal({"cwd": str(tmp_path)}) is None
