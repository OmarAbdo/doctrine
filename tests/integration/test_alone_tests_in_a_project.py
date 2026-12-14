"""Epic fast, scoped, guaranteed CI, step 2.4: in a real project, a test marked alone runs in a run
of its own after the parallel one, and the check passes with both."""

from pathlib import Path

import pytest
from support.projects import write

from doctrine.adapters.cli.commands import check_commands
from doctrine.adapters.tools.subprocess_runner import SubprocessRunner

ALONE = (
    "from pathlib import Path\n\n"
    "import pytest\n\n\n"
    "@pytest.mark.alone\n"
    "def test_window() -> None:\n"
    '    (Path(__file__).parent / "ran.txt").write_text("alone", encoding="utf-8")\n'
)
SHARED = "def test_shared() -> None:\n    assert True\n"


def test_the_alone_test_runs_after_the_others(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # This test checks parallel runs: it switches off the one worker a run inside the tests gets.
    for name in ("DOCTRINE_PINNED", "PYTEST_XDIST_WORKER"):
        monkeypatch.delenv(name, raising=False)
    runs: list[tuple[list[str], str]] = []
    real_run = SubprocessRunner.run

    def recording(runner: SubprocessRunner, name: str, arguments: list[str]):  # type: ignore[no-untyped-def]
        result = real_run(runner, name, arguments)
        if name == "pytest":
            runs.append((list(arguments), result.output))
        return result

    monkeypatch.setattr(SubprocessRunner, "run", recording)
    write(project, "tests/integration/test_window.py", ALONE)
    write(project, "tests/unit/test_shared.py", SHARED)
    assert check_commands.check_command(project, selection="full") == 0
    (parallel_run, _), (alone_run, _) = runs
    assert "not alone" in parallel_run
    assert alone_run[alone_run.index("-m") + 1] == "alone"
    assert (project / "tests" / "integration" / "ran.txt").read_text(encoding="utf-8") == "alone"
