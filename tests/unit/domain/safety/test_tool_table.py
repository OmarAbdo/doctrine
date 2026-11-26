import pytest

from doctrine.domain.safety.tools import BUILT_IN, parse_tool_table, rule_for

TABLE = parse_tool_table(
    {
        "tool": [
            {"names": ["mcp__filesystem__write_file"], "judge": "edit", "paths": ["path"]},
            {"names": ["mcp__github__get_*"], "judge": "allow"},
            {"names": ["mcp__github__*"], "judge": "refuse", "reason": "GitHub goes through git"},
        ]
    }
)


def test_the_shell_and_file_tools_are_always_judged_first() -> None:
    table = parse_tool_table({"tool": [{"names": ["Bash"], "judge": "allow"}]})
    rule = rule_for(table, "Bash")
    assert rule is not None and rule.judge == "shell"


def test_a_tool_is_judged_by_the_first_entry_that_names_it() -> None:
    read, write = rule_for(TABLE, "mcp__github__get_issue"), rule_for(TABLE, "mcp__github__push")
    assert read is not None and read.judge == "allow"
    assert write is not None and write.reason == "GitHub goes through git"


def test_a_file_tool_names_the_inputs_that_hold_its_paths() -> None:
    rule = rule_for(TABLE, "mcp__filesystem__write_file")
    assert rule is not None and rule.paths == ("path",)


def test_a_tool_the_table_does_not_name_has_no_rule() -> None:
    assert rule_for(TABLE, "mcp__somewhere__anything") is None
    assert rule_for(BUILT_IN, "Read") is None


def test_an_entry_with_an_unknown_judge_is_refused() -> None:
    with pytest.raises(ValueError, match="judge"):
        parse_tool_table({"tool": [{"names": ["Read"], "judge": "maybe"}]})
