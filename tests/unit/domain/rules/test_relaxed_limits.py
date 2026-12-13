"""Omar's decision of 2026-11-23 (#34), step 3.3 of the epic: a project could only tighten a limit,
so a real exception (a solver's six-input math, a framework's deep classes) had to loosen doctrine's
rule table for every project. A project may now relax a limit in its own doctrine.toml with a
written reason, and the goalposts gate holds it until the approver signs off. The review limits
(item size, items per epic) are never relaxed."""

import pytest

from doctrine.domain.governance.contract import parse_contract
from doctrine.domain.governance.goalposts import limit_changes
from doctrine.domain.rules.table import LooseningError, parse_rule_table, tighten

TABLE = parse_rule_table(
    {"limits": {"parameters": {"max": 4}, "item_lines": {"max": 400}, "diff_coverage": {"min": 85}}}
)
BASE = {
    "project": {"name": "solver", "doctrine_version": "0.5.3", "approver": "OmarAbdo"},
    "outcome": {"metric": "solved", "command": ["python", "-m", "m"], "baseline": 1},
    "services": [{"name": "core", "path": "src", "profile": "python", "architecture": "hexagonal"}],
}
REASON = "the solver's math functions take six inputs"


def with_limits(limits: dict) -> dict:
    return {**BASE, "limits": limits}


def test_a_limit_relaxed_with_a_reason_holds() -> None:
    contract = parse_contract(with_limits({"parameters": {"max": 6, "reason": REASON}}))
    assert contract.limits == {"parameters": 6}
    assert contract.limit_reasons == {"parameters": REASON}
    table = tighten(TABLE, contract.limits, contract.limit_reasons)
    assert table.limit("parameters") == 6


def test_a_relaxed_limit_without_a_reason_is_refused() -> None:
    with pytest.raises(LooseningError, match="reason"):
        tighten(TABLE, {"parameters": 6})


def test_a_min_limit_relaxes_with_its_own_bound() -> None:
    contract = parse_contract(with_limits({"diff_coverage": {"min": 70, "reason": "legacy code"}}))
    assert tighten(TABLE, contract.limits, contract.limit_reasons).limit("diff_coverage") == 70


def test_the_review_limits_are_never_relaxed() -> None:
    with pytest.raises(LooseningError, match="never"):
        tighten(TABLE, {"item_lines": 900}, {"item_lines": "a big change"})


def test_a_tightened_limit_needs_no_reason() -> None:
    assert tighten(TABLE, {"parameters": 3}).limit("parameters") == 3


def test_a_new_relaxed_limit_waits_for_the_approver() -> None:
    before = parse_contract(BASE)
    after = parse_contract(with_limits({"parameters": {"max": 6, "reason": REASON}}))
    assert limit_changes(before, after, TABLE) == ["limit parameters: rule table -> 6"]


def test_a_limit_table_without_its_bound_is_a_contract_problem() -> None:
    with pytest.raises(ValueError, match="needs a max or a min"):
        parse_contract(with_limits({"parameters": {"reason": REASON}}))
