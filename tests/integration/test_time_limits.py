"""Each test has a time limit by its kind (rules.toml), and a whole test run has none, so a growing
suite never hits a wall while a hung test still fails fast."""

import tomllib
from pathlib import Path

import pytest
from support.projects import write

from doctrine.adapters.tools import subprocess_runner
from doctrine.adapters.tools.plugins import doctrine_test_limits
from doctrine.adapters.tools.subprocess_runner import PLUGIN, SubprocessRunner, TimeLimits
from doctrine.domain.rules.table import parse_rule_table

RULES = Path(__file__).resolve().parents[2] / "rules" / "rules.toml"
SLOW = "import time\n\n\ndef test_slow() -> None:\n    time.sleep(3)\n"
MARKED = (
    "import time\n\nimport pytest\n\n\n@pytest.mark.timeout(100)\n"
    "def test_slow() -> None:\n    time.sleep(3)\n"
)
SHORT = "import time\n\n\ndef test_short_{0}() -> None:\n    time.sleep(1)\n"


def runner(root: Path) -> SubprocessRunner:
    return SubprocessRunner(root, [root], limits=TimeLimits(unit=1, integration=60))


def test_the_rule_table_gives_unit_tests_5_seconds_and_other_tests_60() -> None:
    table = parse_rule_table(tomllib.loads(RULES.read_text(encoding="utf-8")))
    assert TimeLimits.from_rules(table) == TimeLimits(unit=5, integration=60)


def test_the_runner_loads_the_limits_plugin_by_its_module_name() -> None:
    assert doctrine_test_limits.__name__.rsplit(".", 1)[-1] == PLUGIN


def test_a_unit_test_over_its_limit_fails_the_run(tmp_path: Path) -> None:
    write(tmp_path, "tests/unit/test_slow.py", SLOW)
    result = runner(tmp_path).run("pytest", ["-q", "-p", "no:cacheprovider", "tests"])
    assert not result.passed
    assert "Timeout" in result.output


def test_a_test_s_own_marker_can_not_loosen_its_limit(tmp_path: Path) -> None:
    write(tmp_path, "tests/unit/test_marked.py", MARKED)
    result = runner(tmp_path).run("pytest", ["-q", "-p", "no:cacheprovider", "tests/unit"])
    assert not result.passed
    assert "Timeout" in result.output


def test_a_run_without_pytest_timeout_fails_instead_of_running_unlimited(tmp_path: Path) -> None:
    write(tmp_path, "tests/unit/test_slow.py", SLOW)
    arguments = ["-q", "-p", "no:cacheprovider", "-p", "no:timeout", "tests"]
    result = runner(tmp_path).run("pytest", arguments)
    assert not result.passed
    assert "pytest-timeout" in result.output


def test_an_integration_test_gets_the_integration_limit(tmp_path: Path) -> None:
    write(tmp_path, "tests/integration/test_slow.py", SLOW)
    result = runner(tmp_path).run("pytest", ["-q", "-p", "no:cacheprovider", "tests"])
    assert result.passed, result.output


def test_a_whole_test_run_has_no_time_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three tests of one second each pass, though the other tools' cap is set to one second."""
    monkeypatch.setattr(subprocess_runner, "TIMEOUT_SECONDS", 1)
    for number in range(3):
        write(tmp_path, f"tests/integration/test_short_{number}.py", SHORT.format(number))
    result = runner(tmp_path).run("pytest", ["-q", "-p", "no:cacheprovider", "tests"])
    assert result.passed, result.output
