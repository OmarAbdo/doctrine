"""`doctrine ci coverage`: the lines a pull request changes must be run by its tests."""

import os
import tempfile
from pathlib import Path

from doctrine.adapters.cli.commands.check_commands import project_test_runs, runner_for
from doctrine.adapters.cli.console import complain, load_project, say, shorten
from doctrine.adapters.cli.gates.red_first import failing_tests, first_breaking_merge
from doctrine.adapters.cli.gates.release_gate import RELEASE_LEFT_TO_ITEMS, is_release
from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.tools.git_repository import GitRepository
from doctrine.application.check import NO_TESTS_COLLECTED
from doctrine.application.python_tools import coverage_settings

REPORT_FILE = "coverage.xml"
SETTINGS = "DOCTRINE_COVERAGE_SETTINGS"  # read by the doctrine_coverage pytest plugin


def coverage_command(cwd: Path, base: str) -> int:
    project = load_project(cwd)
    if is_release(GitRepository(project.root)):
        say(RELEASE_LEFT_TO_ITEMS)
        return 0
    with tempfile.TemporaryDirectory(prefix="doctrine-coverage-") as folder:
        settings = Path(folder) / "coveragerc"
        sources = [service.path for service in project.contract.services]
        data_file = (project.root / ".coverage").as_posix()
        settings.write_text(coverage_settings(sources, data_file), encoding="utf-8")
        os.environ[SETTINGS] = str(settings)
        try:
            failed = measure(project, f"--rcfile={settings}", base)
        finally:
            del os.environ[SETTINGS]
    if failed is not None:
        return failed
    minimum = project.rules.limit("diff_coverage")
    result = runner_for(project).run(
        "diff-cover", [REPORT_FILE, f"--compare-branch={base}", f"--fail-under={minimum}"]
    )
    say(shorten(result.output))
    if not result.passed:
        complain(f"Changed lines need at least {minimum}% coverage by tests.")
    return 0 if result.passed else 1


def measure(project: Project, settings: str, base: str) -> int | None:
    """The suite under coverage, on the service's workers, into REPORT_FILE; the gate's answer
    when there is nothing more to judge, None when diff-cover decides."""
    # Every test: diff coverage needs the tests that run the changed lines, whatever a testmon
    # record says (a record of the item's own code selected none of them; found 2026-12-14).
    runner = runner_for(project)
    # The plugin measures the tests where they run, the workers included, not what they start.
    runs = [
        runner.run("pytest", ["-p", "doctrine_coverage", *run])
        for run in project_test_runs(project, [])
    ]
    if all(run.exit_code == NO_TESTS_COLLECTED for run in runs):
        # A new project before its first test; the test_kinds rule demands one for every module.
        say("No tests yet: the project has no code for this pull request's lines to cover.")
        return 0
    failed = [run for run in runs if not run.passed and run.exit_code != NO_TESTS_COLLECTED]
    if failed:
        complain(f"The tests failed under coverage:\n{shorten(failed[0].output)}")
        name_the_breaking_merge(project, "\n".join(run.output for run in failed), base)
        return 1
    runner.run("coverage", ["combine", settings])
    runner.run("coverage", ["xml", settings, "-o", REPORT_FILE])
    return None


def name_the_breaking_merge(project: Project, output: str, base: str) -> None:
    """An epic's whole run failed (D30, step 2.9): the merge into it where the failing tests first
    fail is the item that broke them."""
    git = GitRepository(project.root)
    branch = os.environ.get("GITHUB_HEAD_REF") or git.current_branch()
    failing = failing_tests(output)
    if not branch.startswith("epic/") or not failing:
        return
    culprit = first_breaking_merge(project, git, base, failing)
    if culprit:
        complain(f"They first fail at this merge into {branch}: {culprit}")
