"""`doctrine ci mutation`: the tests must notice when the domain and application code a pull
request changed is broken on purpose (mutants); the share they catch must reach the rule table's
mutation_score."""

from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.cli.gates.release_gate import RELEASE_LEFT_TO_ITEMS, is_release
from doctrine.adapters.storage.audit_results import audited, fingerprint, record_audit
from doctrine.adapters.tools.git_repository import GitRepository
from doctrine.adapters.tools.mutation_trial import (
    MutantTrial,
    changed_modules,
    every_module,
    unit_tests_of,
)
from doctrine.application.mutation import ChangedModule, MutationReport, run_mutants

EVERY_MUTANT = 10**9  # the audit samples nothing


def mutation_command(cwd: Path, base: str) -> int:
    project = load_project(cwd)
    git = GitRepository(project.root)
    if is_release(git):
        say(RELEASE_LEFT_TO_ITEMS)
        return 0
    changed = list(changed_modules(project, git, base))
    if not changed:
        say("No domain or application code changed: nothing to mutate.")
        return 0
    with MutantTrial(project) as trial:
        # Each mutant runs the unit tests once; the rule table says how many a change gets.
        budget = project.rules.limit("mutants_per_change")
        report = run_mutants(changed, budget, trial.tests_fail)
    minimum = project.rules.limit("mutation_score")
    killed = report.total - len(report.survivors)
    say(f"{killed} of {report.total} mutants killed ({report.score:.0%}; minimum {minimum}%).")
    if report.score * 100 >= minimum:
        return 0
    for survivor in report.survivors:
        complain(f"  survived: {survivor}")
    complain("The tests don't notice these changes: assert what the changed code does.")
    return 1


def audited_module(
    trial: MutantTrial, module: ChangedModule, done: dict[tuple[str, str], MutationReport]
) -> tuple[MutationReport, bool]:
    """The module's result, from an earlier run when its content hasn't changed since."""
    earlier = done.get((module.path, fingerprint(module.source)))
    if earlier is not None:
        return earlier, True
    tests = unit_tests_of(trial.project, module.path)
    report = run_mutants(
        [module], EVERY_MUTANT, lambda path, source: trial.tests_fail(path, source, tests)
    )
    record_audit(trial.project.root, module.path, module.source, report)
    return report, False


def audit_command(cwd: Path) -> int:
    """Every mutant of every domain and application module as it is now (#33's sibling: the gate
    only sees changed lines). Long on a big project; a second run resumes."""
    project = load_project(cwd)
    done, survivors = audited(project.root), 0
    with MutantTrial(project) as trial:
        for module in every_module(project):
            report, before = audited_module(trial, module, done)
            survivors += len(report.survivors)
            if report.total:
                killed = report.total - len(report.survivors)
                note = " (audited before)" if before else ""
                say(f"{module.path}: {killed} of {report.total} killed{note}")
            for survivor in report.survivors:
                say(f"  survived: {survivor}")
    say(f"{survivors} mutants survived: each needs an assertion that would notice it.")
    return 1 if survivors else 0
