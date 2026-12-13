"""The pytest plugin the coverage gate loads (`-p doctrine_coverage`): coverage of the tests in the
process that runs them, each pytest-xdist worker included, and in no process the tests start (a
project's tools, a mutant's test run). Measuring those too made the slowest tests four times slower
and past their time limit (found on 2026-12-12).

It starts when it is imported, before any conftest, so a module's top lines count; each process
writes a data file of its own, which `coverage combine` joins. It imports nothing of doctrine."""

import os

import coverage
import pytest

SETTINGS = "DOCTRINE_COVERAGE_SETTINGS"  # the settings file, set by the coverage gate


def measurement() -> coverage.Coverage | None:
    """The coverage gate's measurement for this process: none outside the gate, and none when
    this process already measures (the plugin imported a second time, under another name)."""
    if SETTINGS not in os.environ or coverage.Coverage.current() is not None:
        return None
    return coverage.Coverage(config_file=os.environ[SETTINGS])


MEASURED = measurement()
if MEASURED is not None:
    MEASURED.start()


def pytest_unconfigure(config: pytest.Config) -> None:
    """The end of this process's tests: its measurement is written down."""
    del config
    if MEASURED is not None:
        MEASURED.stop()
        MEASURED.save()
