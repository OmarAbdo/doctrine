"""Decision 28: outside a doctrine project the tool table judges only doctrine's own files."""

from dataclasses import replace

from doctrine.application.guard import ToolEvent, decide_tool_use

from unit.application.test_guard_tools import SITUATION

OUTSIDE = replace(SITUATION, root=None, source_roots=(), item=None, branch="main")


def test_outside_a_project_a_tool_the_table_does_not_know_runs() -> None:
    event = ToolEvent(tool="mcp__gmail__send_email", tool_input={})
    assert decide_tool_use(event, OUTSIDE).allowed


def test_outside_a_project_a_tool_the_table_refuses_runs() -> None:
    event = ToolEvent(tool="mcp__github__merge_pull_request", tool_input={})
    assert decide_tool_use(event, OUTSIDE).allowed


def test_inside_a_project_the_same_tool_is_still_refused() -> None:
    event = ToolEvent(tool="mcp__github__merge_pull_request", tool_input={})
    decision = decide_tool_use(event, SITUATION)
    assert not decision.allowed
    assert decision.reason == "Omar merges"
