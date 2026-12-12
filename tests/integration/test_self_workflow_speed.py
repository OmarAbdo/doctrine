"""Epic fast, scoped, guaranteed CI, step 2.3: doctrine's own pull request job ran the whole suite
twice (`doctrine check`, then the coverage gate) and built a fresh environment every time, about
5.5 of its 5 to 10 minutes. Read as text: no YAML parser among the pinned tools."""

from pathlib import Path

SELF = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "self.yml"


def workflow() -> str:
    """The `self` job: the gates. The `merge` job after it keeps its own environment."""
    return SELF.read_text(encoding="utf-8").split("\n  merge:", 1)[0]


def test_a_pull_request_runs_every_rule_and_gate_in_one_step() -> None:
    """`doctrine ci all` runs the suite once, under coverage, for the rules and coverage gates."""
    text = workflow()
    assert "doctrine ci all --base" in text
    assert "doctrine ci coverage" not in text


def test_the_gitea_job_keeps_its_tools_while_the_pinned_list_is_unchanged() -> None:
    text = workflow()
    assert "sha256sum requirements/tools.txt" in text
    assert "doctrine-ci/tools-" in text


def test_doctrine_runs_from_the_checkout_never_from_the_kept_tools() -> None:
    """Installed into the kept environment, doctrine would point at whichever job installed it
    last; a second job running at the same time would test that job's code."""
    text = workflow()
    assert "pip install --no-deps -e ." not in text
    assert "PYTHONPATH=" in text
