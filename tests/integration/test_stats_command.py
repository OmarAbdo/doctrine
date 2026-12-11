"""Item 84: `doctrine test` and `doctrine check` record their duration in .doctrine/durations.jsonl,
apart from the evidence log, so a release that doesn't know durations still reads the evidence.
`doctrine stats` adds the time up per item."""

import json
from pathlib import Path

import pytest
from support.projects import write

from doctrine.adapters.cli.commands import check_commands, stats_command
from doctrine.adapters.cli.main import main
from doctrine.adapters.storage.metric_log import record_duration
from doctrine.adapters.storage.state_store import StateStore

PASSING = "def test_passes() -> None:\n    assert True\n"


def test_a_test_run_records_how_long_it_took_outside_the_evidence_log(project: Path) -> None:
    write(project, "tests/unit/test_timed.py", PASSING)
    assert check_commands.test_command(project, ["tests/unit/test_timed.py"]) == 0
    folder = StateStore(project).folder
    last = json.loads((folder / "durations.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert last["kind"] == "test"
    assert last["seconds"] > 0
    evidence = (folder / "evidence.jsonl").read_text(encoding="utf-8")
    assert "seconds" not in evidence


def test_stats_adds_up_the_time_of_each_item(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    record_duration(project, "test", 90.0)
    StateStore(project).update(item="7")
    record_duration(project, "test", 90.0)
    record_duration(project, "check", 1830.0)
    monkeypatch.chdir(project)
    assert main(["stats"]) == 0
    out = capsys.readouterr().out
    assert "item 7: 32.0 min" in out
    assert "all items: 33.5 min" in out


def test_stats_says_so_when_nothing_was_timed(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert stats_command.stats_command(project) == 0
    assert "No timed runs yet" in capsys.readouterr().out
