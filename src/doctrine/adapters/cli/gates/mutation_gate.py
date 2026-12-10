"""`doctrine ci mutation`: the tests must notice when the domain and application code a pull
request changed is broken on purpose (mutants); the share they catch must reach the rule table's
mutation_score."""

from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.cli.gates.release_gate import RELEASE_LEFT_TO_ITEMS, is_release
from doctrine.adapters.tools.git_repository import GitRepository
from doctrine.adapters.tools.mutation_trial import MutantTrial, changed_modules
from doctrine.application.mutation import run_mutants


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
