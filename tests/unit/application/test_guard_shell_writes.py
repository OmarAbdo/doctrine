"""Epic fast, scoped, guaranteed CI, step 3.5 (Omar's decision 4): a file tool's edit of a source
file needed an active item, its scope and, for a feature or fix, the red run; the same change made
with `sed -i`, a redirection or a script needed none of them. A shell command that writes files
and names a source file is now judged like an edit of that file."""

from dataclasses import replace

from doctrine.application.guard import Situation, ToolEvent, decide_tool_use
from doctrine.domain.governance.work_item import WorkItem

ITEM = WorkItem(id="7", title="Search by city", kind="feature", scope=("src/jobs/search/**",))
READY = Situation(
    root="D:/work/jobs",
    source_roots=("src/jobs",),
    branch="item/7-search-by-city",
    item=ITEM,
    red_seen=True,
    line_stopped=False,
    unchecked_changes=False,
)


def shell(command: str) -> ToolEvent:
    return ToolEvent(tool="Bash", tool_input={"command": command})


def test_a_shell_write_inside_the_scope_is_allowed() -> None:
    assert decide_tool_use(shell("sed -i 's/a/b/' src/jobs/search/query.py"), READY).allowed


def test_a_shell_write_outside_the_scope_is_refused() -> None:
    decision = decide_tool_use(shell("echo x >> src/jobs/mail/send.py"), READY)
    assert not decision.allowed
    assert "outside item 7" in decision.reason


def test_a_shell_write_without_an_item_is_refused() -> None:
    command = "sed -i 's/a/b/' D:/work/jobs/src/jobs/search/query.py"
    decision = decide_tool_use(shell(command), replace(READY, item=None))
    assert not decision.allowed
    assert "doctrine item start" in decision.reason


def test_a_script_that_writes_a_source_file_before_the_red_run_is_refused() -> None:
    script = "python - <<'PY'\nopen('src/jobs/search/query.py', 'w').write('x')\nPY"
    decision = decide_tool_use(shell(script), replace(READY, red_seen=False))
    assert not decision.allowed
    assert "failing test first" in decision.reason


def test_reading_a_source_file_writes_nothing_and_passes() -> None:
    reading = "grep -n def src/jobs/mail/send.py"
    assert decide_tool_use(shell(reading), replace(READY, item=None)).allowed


def test_writing_a_test_file_needs_no_red_run() -> None:
    command = "echo x >> tests/unit/test_query.py"
    assert decide_tool_use(shell(command), replace(READY, red_seen=False)).allowed


def test_a_description_that_names_source_files_is_only_written_down() -> None:
    command = "cat > body.md <<'EOF'\nChanged src/jobs/mail/send.py.\nEOF"
    assert decide_tool_use(shell(command), replace(READY, item=None)).allowed


def test_only_the_command_that_writes_is_judged() -> None:
    command = "git add src/jobs/mail/send.py && echo done >> notes.txt"
    assert decide_tool_use(shell(command), replace(READY, item=None)).allowed
