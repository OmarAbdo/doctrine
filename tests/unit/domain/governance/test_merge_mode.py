"""Omar's decision 2 (2026-12-10): a project chooses whether CI merges an item once its gates pass
(auto) or the approver merges it (approval)."""

import pytest

from doctrine.domain.governance.contract import ContractError, parse_contract
from doctrine.domain.governance.goalposts import contract_changes
from doctrine.domain.governance.merging import merge_refusal
from doctrine.domain.rules.table import parse_rule_table

TABLE = parse_rule_table({"limits": {"function_lines": {"max": 40}}})
BASE = {
    "project": {"name": "jobs", "doctrine_version": "0.5.0", "approver": "OmarAbdo"},
    "outcome": {"metric": "sent per day", "command": ["python", "-m", "m"], "baseline": 10},
    "services": [{"name": "core", "path": "src", "profile": "python", "architecture": "hexagonal"}],
}


def with_mode(mode: str) -> dict:
    return {**BASE, "merge": {"mode": mode}}


def test_without_a_merge_section_the_approver_merges() -> None:
    assert parse_contract(BASE).merge_mode == "approval"


def test_a_project_can_choose_auto() -> None:
    assert parse_contract(with_mode("auto")).merge_mode == "auto"


def test_an_unknown_mode_is_a_contract_problem() -> None:
    with pytest.raises(ContractError, match="merge.mode"):
        parse_contract(with_mode("sometimes"))


def test_turning_auto_on_needs_the_approver() -> None:
    before, after = parse_contract(with_mode("approval")), parse_contract(with_mode("auto"))
    assert contract_changes(before, after, TABLE) == ["merge mode: approval -> auto"]


def test_turning_auto_off_is_free() -> None:
    before, after = parse_contract(with_mode("auto")), parse_contract(with_mode("approval"))
    assert contract_changes(before, after, TABLE) == []


def test_in_auto_an_item_branch_merges() -> None:
    assert merge_refusal("auto", "item/7-search-by-city") is None


def test_in_approval_nothing_merges_by_itself() -> None:
    reason = merge_refusal("approval", "item/7-search-by-city")
    assert reason is not None and "approver" in reason


@pytest.mark.parametrize("branch", ["epic/fast", "develop", "item7", ""])
def test_only_item_branches_merge_by_themselves(branch: str) -> None:
    reason = merge_refusal("auto", branch)
    assert reason is not None and "item" in reason
