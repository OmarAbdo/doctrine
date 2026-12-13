"""Epic fast, scoped, guaranteed CI, step 2.4: with the tests on pytest-xdist's workers, coverage
measured only the process that started them, and every changed line looked untested. Coverage now
measures each process that runs tests, each into a data file of its own, joined afterwards."""

from doctrine.application.python_tools import coverage_settings


def test_each_process_that_runs_tests_writes_its_own_data() -> None:
    settings = coverage_settings(["src/jobs"], "C:/work/jobs/.coverage").splitlines()
    assert "[run]" in settings
    assert "parallel = true" in settings


def test_the_processes_the_tests_start_are_not_measured() -> None:
    """A project's tools and a mutant's test run, measured as well, took four times longer."""
    assert "patch" not in coverage_settings(["src/jobs"], "C:/work/jobs/.coverage")


def test_it_measures_the_services_code_into_the_projects_data_file() -> None:
    settings = coverage_settings(["src/jobs", "src/mail"], "C:/work/jobs/.coverage").splitlines()
    assert "source = src/jobs, src/mail" in settings
    assert "data_file = C:/work/jobs/.coverage" in settings
