"""`doctrine check` and `doctrine test`: the gate every claim of "it works" rests on."""

import time
import subprocess
from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say, shorten
from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.storage.evidence_log import EvidenceLog
from doctrine.adapters.storage.metric_log import record_duration
from doctrine.adapters.storage.state_store import StateStore
from doctrine.adapters.tools.git_repository import (
    GitError,
    GitRepository,
    leave_the_hooks_repository,
    working_tree_id,
)
from doctrine.adapters.tools.project_environment import ProjectEnvironment, import_roots
from doctrine.adapters.tools.subprocess_runner import (
    LeavingOut,
    Selecting,
    SubprocessRunner,
    TimeLimits,
)
from doctrine.application.check import (
    CheckReport,
    has_alone_tests,
    runs_of_tests,
    check_python_service,
    judged,
)


def runner_for(project: Project) -> SubprocessRunner:
    python = ProjectEnvironment(project).python()
    limits = TimeLimits.from_rules(project.rules)
    return SubprocessRunner(project.root, import_roots(project), python, limits)


def report_lines(service_name: str, report: CheckReport) -> list[str]:
    lines = [f"{service_name}: {'passed' if report.passed else 'FAILED'}"]
    lines += [f"  {finding}" for finding in report.findings]
    for result in report.failed_tools:
        lines.append(f"  {result.name} failed:\n{shorten(result.output)}")
    return lines


def check_command(
    cwd: Path, left_out: frozenset[str] = frozenset(), selection: str = "affected"
) -> int:
    project = load_project(cwd)
    runner = LeavingOut(Selecting(runner_for(project), selection, project.root), left_out)
    passed, started = True, time.monotonic()
    for service in project.contract.services:
        if service.profile != "python":
            complain(f"{service.name}: the {service.profile} profile isn't built yet; check FAILED")
            passed = False
            continue
        report = check_python_service(service, project.rules, project.sources(service), runner)
        say("\n".join(report_lines(service.name, report)))
        passed = passed and report.passed
    state = StateStore(project.root)
    without = f"without {', '.join(sorted(left_out))}" if left_out else ""
    detail = without or tests_run(selection)
    EvidenceLog(project.root).record("check", "passed" if passed else "failed", detail=detail)
    record_duration(project.root, "check", time.monotonic() - started)
    if passed:
        state.update(unchecked=False, stop_blocks=0, checked_tree=tree_of(project.root))
    return 0 if passed else 1


def tree_of(root: Path) -> str:
    """The tree a passing check judged, or "" outside a git repository."""
    try:
        return working_tree_id(GitRepository(root))
    except (GitError, OSError, subprocess.CalledProcessError):
        return ""


def precommit_command(cwd: Path) -> int:
    """What the pre-commit hook runs: the check, unless the last one passed on exactly the files
    this commit holds (`doctrine check` by hand, then the commit, ran the suite twice)."""
    project = load_project(cwd)
    repository = GitRepository(project.root)
    checked = str(StateStore(project.root).load().get("checked_tree", ""))
    staged = repository.git("write-tree").strip()
    if checked and checked == staged and not StateStore(project.root).unchecked_changes():
        say("doctrine check passed on exactly these files; not running it again.")
        return 0
    leave_the_hooks_repository(repository)
    return check_command(cwd)


def tests_run(selection: str) -> str:
    """What the evidence log says ran."""
    return "all tests" if selection == "full" else "affected tests"


def project_test_runs(project: Project, paths: list[str]) -> list[list[str]]:
    """The project's test runs: in parallel, and those marked alone after them."""
    services = project.contract.services
    alone = any(has_alone_tests(project.sources(service).tests) for service in services)
    return runs_of_tests(services, paths, alone=alone)


def test_command(cwd: Path, paths: list[str], selection: str = "affected") -> int:
    project = load_project(cwd)
    targets = paths or sorted({service.tests for service in project.contract.services})
    started = time.monotonic()
    runner = Selecting(runner_for(project), selection, project.root)
    # Nothing left to run (every test passed on code that hasn't changed since) is green.
    results = [judged(runner.run("pytest", run)) for run in project_test_runs(project, paths)]
    passed = all(each.passed for each in results)
    outcome = "green" if passed else "red"
    detail = f"{' '.join(targets)}; {tests_run(selection)}"
    EvidenceLog(project.root).record("test", outcome, detail=detail)
    record_duration(project.root, "test", time.monotonic() - started)
    say(shorten("\n".join(each.output for each in results)))
    say(f"Recorded a {outcome} test run.")
    return 0 if passed else 1
