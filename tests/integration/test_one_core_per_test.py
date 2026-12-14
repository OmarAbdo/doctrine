"""Found on 2026-12-14: tests that run a check on a sample project started 4 workers of their own,
inside a suite already on 4 workers, and with CI on the same PC their tests went past their time
limits. Omar's design: every test process doctrine starts is pinned to one CPU core and told the
machine has one CPU, so nothing a test starts, a project's own parallel code included, takes more;
and a doctrine run started inside the tests uses one worker. The tests that check parallel runs
switch that off themselves."""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from support.projects import write

from doctrine.adapters.cli.commands import check_commands
from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.tools.plugins import doctrine_cores

TEST_FILE = "tests/unit/test_cores.py"
ONE_CORE = (
    "import ctypes\n"
    "import os\n"
    "import sys\n\n\n"
    "def cores_allowed() -> int:\n"
    '    if sys.platform != "win32":\n'
    "        return len(os.sched_getaffinity(0))\n"
    "    kernel = ctypes.windll.kernel32\n"
    "    kernel.GetCurrentProcess.restype = ctypes.c_void_p\n"
    "    mask, system = ctypes.c_size_t(), ctypes.c_size_t()\n"
    "    kernel.GetProcessAffinityMask.argtypes = [\n"
    "        ctypes.c_void_p, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)\n"
    "    ]\n"
    "    kernel.GetProcessAffinityMask(\n"
    "        kernel.GetCurrentProcess(), ctypes.byref(mask), ctypes.byref(system)\n"
    "    )\n"
    '    return bin(mask.value).count("1")\n\n\n'
    "def test_this_process_has_one_core() -> None:\n"
    "    assert os.cpu_count() == 1\n"
    "    assert cores_allowed() == 1\n"
)


def outside_any_test_run(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DOCTRINE_PINNED", "PYTEST_XDIST_WORKER"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.skipif(sys.platform not in {"win32", "linux"}, reason="CPU affinity")
def test_a_test_process_sees_and_gets_one_core(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside_any_test_run(monkeypatch)
    write(project, TEST_FILE, ONE_CORE)
    assert check_commands.test_command(project, [TEST_FILE], "full") == 0


def test_a_doctrine_run_inside_the_tests_uses_one_worker(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DOCTRINE_PINNED", "0")
    assert Project.load(project).contract.services[0].test_workers == 1


def test_outside_the_tests_the_contract_decides(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outside_any_test_run(monkeypatch)
    assert Project.load(project).contract.services[0].test_workers == 4


def test_each_worker_takes_its_own_core(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw3")
    assert doctrine_cores.worker_index() == 3
    monkeypatch.delenv("PYTEST_XDIST_WORKER")
    assert doctrine_cores.worker_index() == 0


def test_xdists_main_process_stays_unpinned() -> None:
    main = SimpleNamespace(option=SimpleNamespace(numprocesses=4))
    worker = SimpleNamespace(option=SimpleNamespace(numprocesses=4), workerinput={})
    alone = SimpleNamespace(option=SimpleNamespace(numprocesses=None))
    assert doctrine_cores.runs_no_tests(main)  # type: ignore[arg-type]
    assert not doctrine_cores.runs_no_tests(worker)  # type: ignore[arg-type]
    assert not doctrine_cores.runs_no_tests(alone)  # type: ignore[arg-type]
