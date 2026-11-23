import io
import json
from pathlib import Path

import pytest
from support.projects import write

from doctrine.adapters.claude import hooks
from doctrine.adapters.storage.state_store import StateStore

TEMPLATE = Path(__file__).parents[2] / "policy" / "managed-settings.template.json"


def matchers(event: str) -> list[str]:
    groups = json.loads(TEMPLATE.read_text(encoding="utf-8"))["hooks"][event]
    return [str(group.get("matcher", "")) for group in groups]


def test_pre_tool_use_fires_for_every_tool() -> None:
    assert matchers("PreToolUse") == ["*"]


def test_post_tool_use_fires_for_the_filesystem_servers_writes() -> None:
    names = matchers("PostToolUse")[0].split("|")
    assert {"Edit", "mcp__filesystem__write_file", "mcp__filesystem__move_file"} <= set(names)


def test_an_mcp_write_is_reviewed_and_marks_the_project_unchecked(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    StateStore(project).update(unchecked=False)
    path = write(project, "src/sample_jobs/domain/title.py", "import os\n")
    event = {"tool_name": "mcp__filesystem__write_file", "tool_input": {"path": str(path)}}
    payload = io.BytesIO(json.dumps(event).encode("utf-8"))
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(payload, encoding="utf-8"))
    assert hooks.run_hook("post-tool-use") == hooks.BLOCK_EXIT
    assert "F401" in capsys.readouterr().err
    assert StateStore(project).unchecked_changes()
