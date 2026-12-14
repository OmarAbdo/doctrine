"""The pytest plugin doctrine loads into every test run it starts (`-p doctrine_cores`): each
process that runs tests is pinned to one CPU core, and everything it starts inherits the pin, a
project's own parallel code included. With PYTHON_CPU_COUNT=1 from doctrine, code that sizes its
pools by the CPU count sees one. Nothing a test does can take more than its core (Omar's design,
2026-12-14).

DOCTRINE_CORES lists the cores this run may use; worker gwN takes the Nth. A process started by a
pinned one keeps its parent's core. It imports nothing of doctrine."""

import ctypes
import os
import sys

import pytest

PINNED = "DOCTRINE_PINNED"  # set once pinned; a doctrine run inside the tests reads it too


def worker_index() -> int:
    """pytest-xdist's worker number (gw0, gw1, ...), 0 in a run without workers."""
    return int(os.environ.get("PYTEST_XDIST_WORKER", "gw0").removeprefix("gw") or 0)


def pin(core: int) -> None:
    if sys.platform == "win32":
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), 1 << core)
    else:
        os.sched_setaffinity(0, {core})


def runs_no_tests(config: pytest.Config) -> bool:
    """pytest-xdist's main process only hands tests to its workers; they inherit its affinity when
    they start, so it stays unpinned."""
    workers = getattr(config.option, "numprocesses", None)
    return bool(workers) and not hasattr(config, "workerinput")


def pytest_configure(config: pytest.Config) -> None:
    cores = [int(core) for core in os.environ.get("DOCTRINE_CORES", "").split(",") if core]
    if not cores or PINNED in os.environ or runs_no_tests(config):
        return
    core = cores[worker_index() % len(cores)]
    pin(core)
    os.environ[PINNED] = str(core)
