"""Epic fast, scoped, guaranteed CI, item 5.1: how many mutants a pull request gets was the
constant 30 in mutation_gate.py. It comes from the rule table, so a project can raise it."""

from pathlib import Path

import pytest
from support.projects import commit_all, git, write

from doctrine.adapters.cli.gates import mutation_gate
from doctrine.adapters.storage.project_files import base_rule_table
from doctrine.application.mutation import MutationReport

ADULT = "def adult(age: int) -> bool:\n    return age >= 18\n"


def test_the_rule_table_holds_the_mutants_per_change() -> None:
    assert base_rule_table().limit("mutants_per_change") == 30


def test_the_gate_spreads_as_many_mutants_as_the_project_asks_for(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    contract = project / "doctrine.toml"
    raised = "\n[limits]\nmutants_per_change = 45\n"
    contract.write_text(contract.read_text(encoding="utf-8") + raised, encoding="utf-8")
    git(project, "switch", "-q", "-c", "item/1-age")
    write(project, "src/sample_jobs/domain/age.py", ADULT)
    commit_all(project, "Adults")
    asked: list[int] = []

    def counted(_changed: object, budget: int, _fails: object) -> MutationReport:
        asked.append(budget)
        return MutationReport(total=0)

    monkeypatch.setattr(mutation_gate, "run_mutants", counted)
    mutation_gate.mutation_command(project, "main")
    assert asked == [45]
