"""Epic fast, scoped, guaranteed CI, step 2.5, second part (decision D30): pytest-testmon reruns a
test when Python code it ran changes, not when a file it reads does (a rule table, a template, a
sample). doctrine now records the non-Python project files each test opens, and a change to one
reruns the tests that read it."""

import contextlib
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest
from support.projects import write

from doctrine.adapters.cli.commands import check_commands
from doctrine.adapters.tools.data_reads import recorded_reads, stale_tests
from doctrine.adapters.tools.plugins import doctrine_reads
from doctrine.adapters.tools.subprocess_runner import Selecting
from doctrine.application.ports import ToolResult

TEST_FILE = "tests/unit/test_limit.py"
READING = (
    "from pathlib import Path\n\n\n"
    "def test_reads_the_limit() -> None:\n"
    '    assert Path("data/limit.txt").read_text(encoding="utf-8").strip().isdigit()\n'
    '    with (Path(__file__).parent / "runs.txt").open("a", encoding="utf-8") as runs:\n'
    '        runs.write("ran\\n")\n'
)


def runs(project: Path) -> int:
    counted = project / "tests" / "unit" / "runs.txt"
    return len(counted.read_text(encoding="utf-8").splitlines()) if counted.exists() else 0


def test_a_changed_data_file_reruns_the_tests_that_read_it(project: Path) -> None:
    write(project, "data/limit.txt", "40\n")
    write(project, TEST_FILE, READING)
    assert check_commands.test_command(project, [TEST_FILE]) == 0
    assert check_commands.test_command(project, [TEST_FILE]) == 0
    assert runs(project) == 1
    write(project, "data/limit.txt", "50\n")
    assert stale_tests(project) == ["tests/unit/test_limit.py::test_reads_the_limit"]
    assert check_commands.test_command(project, [TEST_FILE]) == 0
    assert runs(project) == 2
    assert stale_tests(project) == []


def test_without_a_record_nothing_is_stale(project: Path) -> None:
    assert stale_tests(project) == []


def test_the_plugin_records_project_files_that_are_not_python() -> None:
    root = doctrine_reads.ROOT
    assert doctrine_reads.project_file(root / "pyproject.toml") == "pyproject.toml"
    assert doctrine_reads.project_file(root / "src" / "doctrine" / "__init__.py") is None
    assert doctrine_reads.project_file(root / ".git" / "HEAD") is None
    assert doctrine_reads.project_file(root.parent / "elsewhere.txt") is None
    assert doctrine_reads.project_file(3) is None


def test_the_plugin_writes_what_each_test_opened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In-process, so the gate's coverage sees it: the plugin itself runs in pytest's processes."""
    write(tmp_path, "data/limit.txt", "40\n")
    monkeypatch.setattr(doctrine_reads, "ROOT", tmp_path.resolve())
    monkeypatch.setattr(doctrine_reads, "RECORD", tmp_path / ".doctrine" / "reads")
    monkeypatch.setattr(doctrine_reads, "READS", {})
    monkeypatch.setattr(doctrine_reads, "CURRENT", [])
    item = SimpleNamespace(nodeid="tests/unit/test_limit.py::test_reads")
    running = doctrine_reads.pytest_runtest_protocol(item, None)
    next(running)
    doctrine_reads.audit("open", (str(tmp_path / "data" / "limit.txt"), "r", 0))
    doctrine_reads.audit("exec", (str(tmp_path / "data" / "limit.txt"),))
    with contextlib.suppress(StopIteration):
        next(running)
    assert doctrine_reads.CURRENT == []
    doctrine_reads.pytest_unconfigure(pytest.Config.__new__(pytest.Config))
    assert list(recorded_reads(tmp_path)) == ["tests/unit/test_limit.py::test_reads"]


def test_without_the_projects_root_the_runner_only_selects() -> None:
    calls: list[list[str]] = []

    class Recording:
        def run(self, name: str, arguments: Sequence[str]) -> ToolResult:
            calls.append([name, *arguments])
            return ToolResult(name=name, passed=True, output="")

    Selecting(Recording()).run("pytest", ["tests"])
    assert calls == [["pytest", "tests", "--testmon"]]
