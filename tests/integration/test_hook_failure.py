import io
import json
from typing import Any

import pytest

from doctrine.adapters.claude import hooks


def crash(event: dict[str, Any]) -> int:
    raise RuntimeError(f"broken by the test ({len(event)} fields)")


def run(name: str, payload: bytes, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(payload), encoding="utf-8"))
    return hooks.run_hook(name)


def refusal(output: str) -> str:
    decision = json.loads(output)["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    return str(decision["permissionDecisionReason"])


def test_a_crash_before_a_tool_call_refuses_the_call(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(hooks.HANDLERS, "pre-tool-use", crash)
    assert run("pre-tool-use", b'{"tool_name": "Bash"}', monkeypatch) == 0
    assert "broken by the test" in refusal(capsys.readouterr().out)


def test_an_event_that_is_not_json_refuses_the_call(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("pre-tool-use", b"{not json", monkeypatch) == 0
    assert "refused" in refusal(capsys.readouterr().out)


def test_a_crash_after_an_edit_goes_back_to_claude(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(hooks.HANDLERS, "post-tool-use", crash)
    assert run("post-tool-use", b"{}", monkeypatch) == hooks.BLOCK_EXIT
    assert "broken by the test" in capsys.readouterr().err


def test_a_crash_at_the_end_of_a_turn_lets_it_end_and_says_why(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setitem(hooks.HANDLERS, "stop", crash)
    assert run("stop", b"{}", monkeypatch) == 0
    assert "broken by the test" in capsys.readouterr().err
