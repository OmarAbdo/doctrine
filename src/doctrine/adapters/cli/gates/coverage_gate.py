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
from doctrine.adapters.tools.subprocess_runner import Selecting, SubprocessRunner
from doctrine.application.check import NO_TESTS_COLLECTED
from doctrine.application.python_tools import coverage_settings

REPORT_FILE = "coverage.xml"
TESTMON_RECORD = ".testmondata"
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


def ci_runner(project: Project) -> SubprocessRunner | Selecting:
    """An item's tests: only those its change affects, by the testmon record the runner keeps
    (decision D30, step 2.6); testmon only reads it while coverage measures. An epic's, or one
    without a record: every test."""
    runner = runner_for(project)
    branch = os.environ.get("GITHUB_HEAD_REF") or GitRepository(project.root).current_branch()
    if branch.startswith("epic/") or not (project.root / TESTMON_RECORD).is_file():
        return runner
    return Selecting(runner, "affected")


def measure(project: Project, settings: str, base: str) -> int | None:
    """The suite under coverage, on the service's workers, into REPORT_FILE; the gate's answer
    when there is nothing more to judge, None when diff-cover decides."""
    runner = ci_runner(project)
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
