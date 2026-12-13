"""Epic fast, scoped, guaranteed CI, step 2.10 (decision D30): an item runs only the tests its
change affects, so the whole suite needs a way to run when Omar has time to spare: a workflow he
starts by hand, on any branch. Read as text: no YAML parser among the pinned tools."""

from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "full-suite.yml"


def test_it_is_started_by_hand_only() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    triggers = text.split("\non:", 1)[1].split("\njobs:", 1)[0]
    assert "workflow_dispatch" in triggers
    assert "pull_request" not in triggers
    assert "push" not in triggers


def test_it_runs_every_test_with_the_kept_tools() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "python -m doctrine check --full" in text
    assert "doctrine-ci/tools-" in text
    assert "PYTHONPATH=" in text
