"""Epic fast, scoped, guaranteed CI, item 0.2: the self-test counted only what doctrine catches,
so a false refusal (StructuredOutput breaking Hunter's scoring, 2026-12-09) never lowered its
score. Calls that must pass are counted too."""

from doctrine.application.selftest import false_refusals
from doctrine.domain.safety.tools import ToolRule

READS = (ToolRule(judge="allow", names=("Read",)),)


def test_a_call_that_must_pass_and_does_is_no_miss() -> None:
    cases = {"shell": [{"command": "pytest -q 2>&1 | tail -5"}], "tool": [{"name": "Read"}]}
    assert false_refusals(cases, READS) == []


def test_a_refused_call_that_must_pass_is_a_miss() -> None:
    cases = {
        "shell": [{"command": "git push origin main"}],
        "edit": [{"path": "work/1-anything.toml"}],
        "tool": [{"name": "mcp__unknown__read"}],
    }
    assert false_refusals(cases, READS) == [
        "tool: mcp__unknown__read",
        "shell: git push origin main",
        "edit: work/1-anything.toml",
    ]
