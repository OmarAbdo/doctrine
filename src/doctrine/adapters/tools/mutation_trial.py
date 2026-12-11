"""Mutation testing on a real project: the lines a change touched in its domain and application
code, and its unit tests run against one mutant at a time in a copy of the project (the project
itself is never modified)."""

import re
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.tools.git_repository import GitRepository
from doctrine.adapters.tools.project_environment import ProjectEnvironment, import_roots
from doctrine.adapters.tools.subprocess_runner import SubprocessRunner, TimeLimits
from doctrine.application.mutation import ChangedModule

HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", re.MULTILINE)
# Adapters are covered by integration tests, which are too slow to run once per mutant.
MUTATED_LAYERS = frozenset({"domain", "application"})
NOT_COPIED = shutil.ignore_patterns(".git", ".venv*", "__pycache__", ".doctrine", "*_cache")


def mutable(project: Project, path: str) -> bool:
    for service in project.contract.services:
        prefix = service.path.rstrip("/") + "/"
        if path.startswith(prefix) and path.endswith(".py"):
            layer = path.removeprefix(prefix).split("/")[0]
            return service.architecture != "hexagonal" or layer in MUTATED_LAYERS
    return False


def changed_lines(diff: str) -> frozenset[int]:
    """The new side's line numbers of every hunk in a `git diff -U0`."""
    lines: set[int] = set()
    for hunk in HUNK.finditer(diff):
        start, count = int(hunk.group(1)), int(hunk.group(2) or 1)
        lines.update(range(start, start + count))
    return frozenset(lines)


def changed_modules(project: Project, git: GitRepository, base: str) -> Iterator[ChangedModule]:
    for path in git.changed_files(base):
        if not mutable(project, path) or not (project.root / path).exists():
            continue
        lines = changed_lines(git.git("diff", "-U0", f"{base}...HEAD", "--", path))
        source = (project.root / path).read_text(encoding="utf-8")
        if lines:
            yield ChangedModule(path=path, source=source, lines=lines)


def every_module(project: Project) -> Iterator[ChangedModule]:
    """Every domain and application module as it is now, each of its lines open to mutants."""
    paths = sorted(
        file.relative_to(project.root).as_posix()
        for service in project.contract.services
        for file in (project.root / service.path).rglob("*.py")
    )
    for path in paths:
        if mutable(project, path):
            source = (project.root / path).read_text(encoding="utf-8")
            yield ChangedModule(path, source, frozenset(range(1, source.count("\n") + 2)))


def dotted_name(project: Project, path: str) -> str:
    for service in project.contract.services:
        prefix = service.path.rstrip("/") + "/"
        if path.startswith(prefix):
            inner = path.removeprefix(prefix).removesuffix(".py").replace("/", ".")
            return f"{service.package}.{inner}"
    return path


def unit_tests_of(project: Project, path: str) -> list[str]:
    """The unit tests that import the module: a mutant there can only be caught by them."""
    name = dotted_name(project, path)
    return sorted(
        file.relative_to(project.root).as_posix()
        for service in project.contract.services
        for file in (project.root / service.tests / "unit").rglob("test_*.py")
        if name in file.read_text(encoding="utf-8")
    )


class MutantTrial:
    """A copy of the project in which one mutant at a time replaces its module."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.folder = Path(tempfile.mkdtemp(prefix="doctrine-mutants-"))
        self.copy = self.folder / "project"

    def __enter__(self) -> "MutantTrial":
        shutil.copytree(self.project.root, self.copy, ignore=NOT_COPIED)
        return self

    def __exit__(self, *details: object) -> None:
        shutil.rmtree(self.folder, ignore_errors=True)

    def runner(self) -> SubprocessRunner:
        python = ProjectEnvironment(self.project).python()
        limits = TimeLimits.from_rules(self.project.rules)
        return SubprocessRunner(self.copy, import_roots(self.project, self.copy), python, limits)

    def tests_fail(self, path: str, mutated: str, tests: list[str] | None = None) -> bool:
        """Whether the unit tests (or the given ones) catch this mutant of `path`."""
        target = self.copy / path
        original = target.read_text(encoding="utf-8")
        target.write_text(mutated, encoding="utf-8")
        unit = tests or sorted(
            {f"{service.tests.rstrip('/')}/unit" for service in self.project.contract.services}
        )
        try:
            result = self.runner().run("pytest", ["-x", "-q", "-p", "no:cacheprovider", *unit])
            return not result.passed
        finally:
            target.write_text(original, encoding="utf-8")
