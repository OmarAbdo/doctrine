"""`doctrine ci all` runs every rule and gate in one step.

The list of gates lived in each CI file, and projects reached it through a reusable workflow in
doctrine's GitHub repository, which Gitea never started. With one command, a CI file on any
platform only installs doctrine and runs it.
"""

from pathlib import Path

import pytest

from doctrine.adapters.cli.gates import all_gates
from doctrine.adapters.cli.main import parser


def test_every_gate_of_doctrine_ci_is_in_all() -> None:
    gates = next(action for action in parser()._actions if action.dest == "command")
    ci = gates.choices["ci"]
    choices = next(action.choices for action in ci._actions if action.dest == "gate")
    # `ci merge` acts after the gates passed; it isn't one of them.
    assert set(choices) - {"all", "merge"} == {name for name, _ in all_gates.GATES} - {"rules"}
    assert all_gates.GATES[0][0] == "rules"


def test_every_gate_runs_and_each_failure_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ran: list[str] = []

    def gate(name: str, result: int):  # type: ignore[no-untyped-def]
        def run(cwd: Path, base: str) -> int:
            ran.append(f"{name} {base}")
            return result

        return name, run

    fakes = (gate("rules", 0), gate("scope", 1), gate("coverage", 0), gate("goalposts", 1))
    monkeypatch.setattr(all_gates, "GATES", fakes)
    assert all_gates.all_command(tmp_path, "origin/develop") == 1
    assert ran == [f"{name} origin/develop" for name in ("rules", "scope", "coverage", "goalposts")]
    assert "Gates that failed: scope, goalposts." in capsys.readouterr().err


def test_all_passes_when_every_gate_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(all_gates, "GATES", (("rules", lambda cwd, base: 0),))
    assert all_gates.all_command(tmp_path, "origin/main") == 0
    assert "Every gate passed." in capsys.readouterr().out
