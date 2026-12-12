"""Epic fast, scoped, guaranteed CI, step 2.4: the suite ran one test at a time. On doctrine's own
suite, 4 workers took 151 s against 347 to 467 s serially (2026-12-11). A service's tests run on
4 workers unless `test_workers` in its [[services]] entry says otherwise; a run of named test
files stays serial, since starting the workers costs more than a few tests take."""

import pytest

from doctrine.application.check import arguments_for_tests
from doctrine.application.python_tools import tool_commands
from doctrine.domain.governance.contract import ContractError, Service, parse_contract
from doctrine.domain.rules.table import parse_rule_table

LIMITS = ("line_length", "complexity", "parameters", "public_methods", "nesting", "file_lines")
RULES = parse_rule_table({"limits": {name: {"max": 10} for name in LIMITS}})
SERVICE = Service(name="core", path="src/jobs", profile="python", architecture="hexagonal")
CONTRACT = {
    "project": {"name": "jobs", "doctrine_version": "0.5.2", "approver": "OmarAbdo"},
    "outcome": {
        "metric": "sent per day",
        "command": ["python", "-m", "m"],
        "baseline": 10,
    },
}


def pytest_arguments(service: Service) -> list[str]:
    commands = {command.name: command.arguments for command in tool_commands(RULES, service)}
    return commands["pytest"]


def with_workers(workers: object) -> dict:
    service = {
        "name": "core",
        "path": "src",
        "profile": "python",
        "architecture": "hexagonal",
    }
    return {**CONTRACT, "services": [{**service, "test_workers": workers}]}


def test_the_check_runs_a_services_tests_on_4_workers() -> None:
    arguments = pytest_arguments(SERVICE)
    assert arguments[arguments.index("-n") + 1] == "4"


def test_one_worker_runs_the_tests_one_at_a_time() -> None:
    serial = Service(
        name="core",
        path="src/jobs",
        profile="python",
        architecture="hexagonal",
        test_workers=1,
    )
    assert "-n" not in pytest_arguments(serial)


def test_a_project_sets_the_workers_in_its_contract() -> None:
    assert parse_contract(with_workers(6)).services[0].test_workers == 6


@pytest.mark.parametrize("workers", [0, -2, "four", 2.5])
def test_workers_must_be_a_whole_number_from_1(workers: object) -> None:
    with pytest.raises(ContractError, match="test_workers"):
        parse_contract(with_workers(workers))


def test_doctrine_test_without_paths_runs_every_service_in_parallel() -> None:
    arguments = arguments_for_tests((SERVICE,), [])
    assert arguments[-1] == "tests"
    assert arguments[arguments.index("-n") + 1] == "4"


def test_doctrine_test_with_paths_runs_them_one_at_a_time() -> None:
    arguments = arguments_for_tests((SERVICE,), ["tests/unit/test_title.py"])
    assert arguments[-1] == "tests/unit/test_title.py"
    assert "-n" not in arguments
