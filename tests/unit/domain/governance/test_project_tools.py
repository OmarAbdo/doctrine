"""Epic fast, scoped, guaranteed CI, step 3.2: an MCP tool doctrine's table doesn't name is refused,
and naming it meant changing rules/tools.toml for every project. A project now names the tools it
uses in its own doctrine.toml, judged after doctrine's table (which it can't override), and each one
it adds waits for its approver in the goalposts gate."""

from doctrine.domain.governance.contract import parse_contract
from doctrine.domain.governance.goalposts import contract_changes
from doctrine.domain.rules.table import parse_rule_table
from doctrine.domain.safety.tools import ToolRule

TABLE = parse_rule_table({"limits": {"parameters": {"max": 4}}})
BASE = {
    "project": {"name": "jobs", "doctrine_version": "0.5.3", "approver": "OmarAbdo"},
    "outcome": {"metric": "sent", "command": ["python", "-m", "m"], "baseline": 1},
    "services": [{"name": "core", "path": "src", "profile": "python", "architecture": "hexagonal"}],
}
SEARCH = {"names": ["mcp__jobs__search*"], "judge": "allow"}


def test_a_project_names_its_tools() -> None:
    contract = parse_contract({**BASE, "tools": [SEARCH]})
    assert contract.tools == (ToolRule(names=("mcp__jobs__search*",), judge="allow"),)


def test_without_tools_a_project_adds_none() -> None:
    assert parse_contract(BASE).tools == ()


def test_an_added_tool_waits_for_the_approver() -> None:
    before, after = parse_contract(BASE), parse_contract({**BASE, "tools": [SEARCH]})
    assert contract_changes(before, after, TABLE) == ["tool added: mcp__jobs__search* (allow)"]


def test_a_removed_tool_needs_no_approval() -> None:
    before, after = parse_contract({**BASE, "tools": [SEARCH]}), parse_contract(BASE)
    assert contract_changes(before, after, TABLE) == []
