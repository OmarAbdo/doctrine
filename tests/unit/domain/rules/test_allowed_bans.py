import pytest

from doctrine.domain.rules.table import allow, parse_rule_table

TABLE = parse_rule_table(
    {"limits": {}, "bans": {"broad_catch": True, "suppression_comments": True}}
)


def test_an_approved_exception_names_a_ban_and_its_files() -> None:
    table = allow(TABLE, {"broad_catch": ("src/app/adapters/hooks.py",)})
    assert table.allowed == {"broad_catch": ("src/app/adapters/hooks.py",)}


def test_no_exceptions_leave_the_table_as_it_is() -> None:
    assert allow(TABLE, {}).allowed == {}


def test_an_exception_for_a_rule_that_is_no_ban_is_refused() -> None:
    with pytest.raises(ValueError, match="function_lines"):
        allow(TABLE, {"function_lines": ("src/app/long.py",)})


def test_suppression_comments_can_not_be_allowed() -> None:
    with pytest.raises(ValueError, match="suppression_comments"):
        allow(TABLE, {"suppression_comments": ("src/app/quiet.py",)})
