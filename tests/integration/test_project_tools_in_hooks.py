"""Epic fast, scoped, guaranteed CI, step 3.2: the tool hook judges a project's own tools, after
doctrine's table."""

from pathlib import Path

from support.projects import write

from doctrine.adapters.claude.situation import situation_for
from doctrine.application.guard import ToolEvent, decide_tool_use

SEARCH = ToolEvent(tool="mcp__jobs__search_offers", tool_input={"city": "Berlin"})
TOOLS = '\n[[tools]]\nnames = ["mcp__jobs__search*"]\njudge = "allow"\n'


def test_a_tool_the_project_names_runs(project: Path) -> None:
    contract = project / "doctrine.toml"
    write(project, "doctrine.toml", contract.read_text(encoding="utf-8") + TOOLS)
    assert decide_tool_use(SEARCH, situation_for(project)).allowed


def test_a_tool_nobody_names_is_still_refused(project: Path) -> None:
    decision = decide_tool_use(SEARCH, situation_for(project))
    assert not decision.allowed
    assert "doesn't know the tool" in decision.reason
