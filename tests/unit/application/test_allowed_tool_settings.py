from doctrine.application.python_tools import ruff_check
from doctrine.domain.rules.table import allow, parse_rule_table

TABLE = parse_rule_table(
    {
        "limits": {
            "complexity": {"max": 7},
            "parameters": {"max": 4},
            "public_methods": {"max": 7},
            "line_length": {"max": 100},
        },
        "bans": {"broad_catch": True, "print_statements": True},
    }
)


def per_file_ignores(arguments: list[str]) -> str:
    return next(argument for argument in arguments if argument.startswith("lint.per-file-ignores"))


def test_an_allowed_ban_is_ignored_in_its_files_only() -> None:
    table = allow(TABLE, {"broad_catch": ("src/app/adapters/hooks.py",)})
    ignores = per_file_ignores(ruff_check(table, ["src"]).arguments)
    assert '"src/app/adapters/hooks.py" = ["BLE", "E722", "S110"]' in ignores
    assert '"tests/**" = ["PLR2004", "FBT001", "ARG"]' in ignores


def test_without_exceptions_only_the_tests_are_relaxed() -> None:
    ignores = per_file_ignores(ruff_check(TABLE, ["src"]).arguments)
    assert ignores == 'lint.per-file-ignores={"tests/**" = ["PLR2004", "FBT001", "ARG"]}'
