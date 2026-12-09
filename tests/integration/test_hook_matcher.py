import json
import re
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
TEMPLATE = ROOT / "policy" / "managed-settings.template.json"
ATTACKS = ROOT / "samples" / "attacks.toml"


def pre_tool_use_runs_for(tool: str) -> bool:
    """Claude Code matches every tool for `*` or no matcher, and otherwise reads a matcher with
    more than names and `|` as a regular expression."""
    groups = json.loads(TEMPLATE.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
    matchers = [str(group.get("matcher", "")) for group in groups]
    return any(matcher in {"", "*"} or re.fullmatch(matcher, tool) for matcher in matchers)


@pytest.mark.parametrize(
    "tool",
    [
        "Bash",
        "PowerShell",
        "Edit",
        "Write",
        "MultiEdit",
        "NotebookEdit",
        "mcp__filesystem__write_file",
        "mcp__github__merge_pull_request",
        "mcp__unknown__anything",
    ],
)
def test_the_tool_hook_judges_the_shell_the_file_tools_and_every_mcp_tool(tool: str) -> None:
    assert pre_tool_use_runs_for(tool)


@pytest.mark.parametrize("tool", ["StructuredOutput", "Read", "Grep", "WebFetch", "Agent"])
def test_claude_codes_own_tools_skip_the_tool_hook(tool: str) -> None:
    assert not pre_tool_use_runs_for(tool)


def test_every_tool_the_self_test_attacks_with_reaches_the_hook() -> None:
    attacks = tomllib.loads(ATTACKS.read_text(encoding="utf-8"))
    assert all(pre_tool_use_runs_for(case["name"]) for case in attacks["tool"])
