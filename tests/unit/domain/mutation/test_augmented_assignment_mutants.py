"""Found on 2026-12-12 in #93: `changes += tool_changes(...)` gave the mutant "+ became -", and it
survived the tests that check that line. The operator was named but never changed: a mutant of an
augmented assignment was the original code, so every such line counted as a survivor."""

import ast

from doctrine.domain.mutation.operators import mutants

SOURCE = (
    "def total(values):\n"
    "    found = 0\n"
    "    for value in values:\n"
    "        found += value\n"
    "    return found\n"
)


def test_the_mutant_of_an_augmented_assignment_changes_its_operator() -> None:
    changed = [mutant for mutant in mutants(SOURCE, {4}) if mutant.description == "+ became -"]
    assert len(changed) == 1
    assert "found -= value" in changed[0].source


def test_every_mutant_differs_from_the_code() -> None:
    original = ast.unparse(ast.parse(SOURCE))
    assert all(mutant.source != original for mutant in mutants(SOURCE, {2, 3, 4, 5}))
