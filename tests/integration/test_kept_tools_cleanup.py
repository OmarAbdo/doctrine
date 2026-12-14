"""Epic fast, scoped, guaranteed CI, step 2.3: CI keeps its pinned tools in
doctrine-ci/tools-<hash> on the runner, a new folder whenever requirements/tools.txt changes, and
nothing removed the old ones. Building a new folder now removes the others. Read as text."""

from pathlib import Path

import pytest

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


@pytest.mark.parametrize("workflow", ["self.yml", "full-suite.yml"])
def test_a_new_tools_folder_removes_the_older_ones(workflow: str) -> None:
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    building = text.split('if [ ! -f "$tools/complete" ]; then', 1)[1].split("fi\n", 1)[0]
    assert "-name 'tools-*'" in building
    assert '! -path "$tools"' in building
