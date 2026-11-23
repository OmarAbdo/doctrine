import json
from pathlib import Path

TEMPLATE = Path(__file__).parents[2] / "policy" / "managed-settings.template.json"
ONE_MINUTE = 60


def test_pre_tool_use_gets_a_minute_before_claude_code_runs_the_call_unchecked() -> None:
    hooks = json.loads(TEMPLATE.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]
    assert [hook["timeout"] for group in hooks for hook in group["hooks"]] == [ONE_MINUTE]
