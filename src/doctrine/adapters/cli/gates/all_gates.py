"""`doctrine ci all`: every rule, then every gate, in one step. A CI file on any platform only
installs doctrine and runs this, so the list of gates lives here, not in each CI file."""

from collections.abc import Callable
from pathlib import Path

from doctrine.adapters.cli.commands.check_commands import check_command
from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.cli.gates import (
    ci_commands,
    coverage_gate,
    description_gate,
    eval_gate,
    mutation_gate,
    release_gate,
)
from doctrine.adapters.tools.git_repository import GitRepository

Gate = Callable[[Path, str], int]


def rules_gate(cwd: Path, _base: str) -> int:
    """Every rule, the tests left to the coverage gate, which runs them under coverage: one run
    of the suite, not two. A release skips the coverage gate, so its tests run here."""
    release = release_gate.is_release(GitRepository(load_project(cwd).root))
    if release:
        return check_command(cwd, selection="full")
    return check_command(cwd, frozenset({"pytest"}))


GATES: tuple[tuple[str, Gate], ...] = (
    ("rules", rules_gate),
    ("scope", release_gate.scope_command),
    ("red-first", ci_commands.red_first_command),
    ("coverage", coverage_gate.coverage_command),
    ("mutation", mutation_gate.mutation_command),
    ("description", lambda _, __: description_gate.description_command()),
    ("evals", eval_gate.evals_command),
    ("goalposts", ci_commands.goalposts_command),
)


def all_command(cwd: Path, base: str) -> int:
    """Runs every gate even after one fails, so a single run shows everything to fix."""
    failed = []
    for name, gate in GATES:
        say(f"== {name}")
        if gate(cwd, base) != 0:
            failed.append(name)
    if failed:
        complain(f"Gates that failed: {', '.join(failed)}.")
        return 1
    say("Every gate passed.")
    return 0
