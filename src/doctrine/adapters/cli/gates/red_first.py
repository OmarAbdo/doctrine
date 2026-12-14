"""The proof that a test was written first: the item's new tests must fail on the code before it."""

import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.tools.git_repository import GitRepository
from doctrine.adapters.tools.project_environment import ProjectEnvironment, import_roots
from doctrine.adapters.tools.subprocess_runner import SubprocessRunner, TimeLimits

NO_TESTS_COLLECTED = 5


@dataclass(frozen=True)
class RedFirstVerdict:
    ok: bool
    message: str


def changed_tests(project: Project, git: GitRepository, base: str) -> list[str]:
    roots = tuple(service.tests.rstrip("/") + "/" for service in project.contract.services)
    added_or_modified = git.git(
        "diff", "--name-only", "--diff-filter=AM", f"{base}...HEAD"
    ).splitlines()
    return [
        path
        for path in added_or_modified
        if path.startswith(roots) and PurePosixPath(path).name.startswith("test_")
    ]


def run_at(project: Project, revision: str, tests: list[str], copied: list[str]) -> int:
    """pytest's exit code for these tests in a worktree of `revision`, with the `copied` files of
    the current tree put in first."""
    git = GitRepository(project.root)
    folder = Path(tempfile.mkdtemp(prefix="doctrine-base-"))
    try:
        git.git("worktree", "add", "--detach", str(folder / "tree"), revision)
        tree = folder / "tree"
        for path in copied:
            (tree / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project.root / path, tree / path)
        python = ProjectEnvironment(project).python()
        limits = TimeLimits.from_rules(project.rules)
        runner = SubprocessRunner(tree, import_roots(project, tree), python, limits)
        return runner.run("pytest", ["-q", "-p", "no:cacheprovider", *tests]).exit_code
    finally:
        git.git("worktree", "remove", "--force", str(folder / "tree"))
        shutil.rmtree(folder, ignore_errors=True)


def run_on_base(project: Project, base: str, tests: list[str]) -> int:
    exit_code = run_at(project, base, tests, copied=tests)
    return 0 if exit_code == 0 else (NO_TESTS_COLLECTED if exit_code == NO_TESTS_COLLECTED else 1)


FAILED = re.compile(r"^FAILED (\S+?)(?: - |$)", re.MULTILINE)  # pytest's summary of a failure


def failing_tests(output: str) -> list[str]:
    """The tests a pytest run's summary names as failed."""
    return FAILED.findall(output)


def first_breaking_merge(
    project: Project, git: GitRepository, base: str, failing: list[str]
) -> str | None:
    """Step 2.9: the first merge into the epic, oldest first, where the failing tests fail; a test
    that doesn't exist yet at a merge doesn't fail there. None when they pass at every one."""
    merges = git.git("log", "--first-parent", "--reverse", "--format=%H %s", f"{base}..HEAD")
    for line in merges.splitlines():
        revision, subject = line.split(" ", 1)
        if run_at(project, revision, failing, copied=[]) == 1:
            return subject
    return None


def tests_fail_on_base(project: Project, git: GitRepository, base: str) -> RedFirstVerdict:
    tests = changed_tests(project, git, base)
    if not tests:
        return RedFirstVerdict(
            ok=False, message="This item needs a new or changed test; there is none."
        )
    outcome = run_on_base(project, base, tests)
    if outcome == 0:
        return RedFirstVerdict(
            ok=False,
            message=f"{', '.join(tests)} pass on the code before this item: "
            "they prove nothing about it.",
        )
    if outcome == NO_TESTS_COLLECTED:
        return RedFirstVerdict(ok=False, message="The changed test files hold no tests.")
    return RedFirstVerdict(
        ok=True, message=f"{', '.join(tests)} fail on the code before this item: written first."
    )
