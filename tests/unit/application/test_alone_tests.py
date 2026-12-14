"""Epic fast, scoped, guaranteed CI, step 2.4: some tests can't share the PC with others (a window,
a browser, a port). A test marked `@pytest.mark.alone` runs after the parallel run, one at a time;
the others keep their workers. A project without such tests runs pytest once, as before."""

from collections.abc import Sequence

from doctrine.application.check import ServiceSources, check_python_service, runs_of_tests
from doctrine.application.ports import ToolResult
from doctrine.application.python_tools import tool_commands
from doctrine.domain.governance.contract import Service
from doctrine.domain.rules.table import parse_rule_table

LIMITS = (
    "line_length",
    "complexity",
    "parameters",
    "public_methods",
    "nesting",
    "file_lines",
    "function_lines",
    "imports_per_module",
    "interface_methods",
    "inheritance_depth",
    "modules_per_folder",
)
RULES = parse_rule_table(
    {"limits": {**{name: {"max": 10} for name in LIMITS}, "name_length": {"min": 3}}}
)
SERVICE = Service(name="core", path="src/jobs", profile="python", architecture="hexagonal")
ALONE = "import pytest\n\n\n@pytest.mark.alone\ndef test_window() -> None:\n    pass\n"


def pytest_runs(alone: bool, service: Service = SERVICE) -> list[list[str]]:
    commands = tool_commands(RULES, service, alone=alone)
    return [command.arguments for command in commands if command.name == "pytest"]


def test_alone_tests_run_after_the_parallel_run() -> None:
    parallel_run, alone_run = pytest_runs(alone=True)
    assert parallel_run[parallel_run.index("-m") + 1] == "not alone"
    assert "-n" in parallel_run
    assert alone_run[alone_run.index("-m") + 1] == "alone"
    assert "-n" not in alone_run


def test_without_alone_tests_pytest_runs_once() -> None:
    (only,) = pytest_runs(alone=False)
    assert "-m" not in only


def test_one_worker_needs_no_second_run() -> None:
    serial = Service(
        name="core", path="src/jobs", profile="python", architecture="hexagonal", test_workers=1
    )
    (only,) = pytest_runs(alone=True, service=serial)
    assert "-m" not in only


class Recording:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, name: str, arguments: Sequence[str]) -> ToolResult:
        self.calls.append([name, *arguments])
        return ToolResult(name=name, passed=True, output="")


def test_the_check_finds_alone_tests_in_the_sources() -> None:
    runner = Recording()
    sources = ServiceSources({}, {"tests/integration/test_window.py": ALONE})
    check_python_service(SERVICE, RULES, sources, runner)
    assert len([call for call in runner.calls if call[0] == "pytest"]) == 2


def test_doctrine_test_splits_its_whole_run_too() -> None:
    assert len(runs_of_tests((SERVICE,), [], alone=True)) == 2
    assert len(runs_of_tests((SERVICE,), ["tests/unit/test_one.py"], alone=True)) == 1
