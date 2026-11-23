from dataclasses import replace

from doctrine.application.guard import Situation, ToolEvent, decide_tool_use
from doctrine.domain.governance.work_item import WorkItem
from doctrine.domain.safety.tools import parse_tool_table

TOOLS = parse_tool_table(
    {
        "tool": [
            {"names": ["Read"], "judge": "allow"},
            {"names": ["mcp__filesystem__write_file"], "judge": "edit", "paths": ["path"]},
            {
                "names": ["mcp__filesystem__move_file"],
                "judge": "edit",
                "paths": ["source", "destination"],
            },
            {"names": ["mcp__github__merge_*"], "judge": "refuse", "reason": "Omar merges"},
        ]
    }
)
SITUATION = Situation(
    root="D:/work/jobs",
    source_roots=("src/jobs",),
    branch="item/7-search",
    item=WorkItem(id="7", title="Search", kind="feature", scope=("src/jobs/search/**",)),
    red_seen=True,
    line_stopped=False,
    unchecked_changes=False,
    tools=TOOLS,
)


def call(tool: str, **tool_input: str) -> ToolEvent:
    return ToolEvent(tool=tool, tool_input=tool_input)


def test_a_tool_the_table_allows_runs() -> None:
    assert decide_tool_use(call("Read", file_path="D:/work/jobs/doctrine.toml"), SITUATION).allowed


def test_a_tool_the_table_does_not_know_is_refused_and_says_where_to_add_it() -> None:
    decision = decide_tool_use(call("mcp__somewhere__anything"), SITUATION)
    assert not decision.allowed
    assert "mcp__somewhere__anything" in decision.reason and "rules/tools.toml" in decision.reason


def test_an_mcp_write_gets_the_same_checks_as_write() -> None:
    inside = call("mcp__filesystem__write_file", path="D:/work/jobs/src/jobs/search/city.py")
    outside = call("mcp__filesystem__write_file", path="D:/work/jobs/src/jobs/other.py")
    ledger = call("mcp__filesystem__write_file", path="D:/work/jobs/work/7-search.toml")
    assert decide_tool_use(inside, SITUATION).allowed
    assert "outside item 7" in decide_tool_use(outside, SITUATION).reason
    assert "doctrine commands only" in decide_tool_use(ledger, SITUATION).reason


def test_a_move_is_judged_on_both_of_its_paths() -> None:
    move = call(
        "mcp__filesystem__move_file",
        source="D:/work/jobs/src/jobs/search/city.py",
        destination="D:/work/jobs/.doctrine/state.json",
    )
    assert not decide_tool_use(move, SITUATION).allowed


def test_a_refused_tool_gives_the_tables_reason() -> None:
    decision = decide_tool_use(call("mcp__github__merge_pull_request"), SITUATION)
    assert not decision.allowed and "Omar merges" in decision.reason


def test_shell_and_edit_tools_keep_their_checks_without_a_table() -> None:
    bare = replace(SITUATION, tools=())
    assert not decide_tool_use(call("Bash", command="git commit --no-verify"), bare).allowed
    assert decide_tool_use(
        call("Edit", file_path="D:/work/jobs/src/jobs/search/a.py"), bare
    ).allowed
