"""The pytest plugin doctrine loads into every test run it starts: each test gets the time limit of
its kind through pytest-timeout, fixtures included. A test under a `unit` folder gets
`unit_test_seconds`, any other test `integration_test_seconds`. The limit goes first among the
test's markers, so a test's own timeout marker can't loosen it. It imports nothing of doctrine:
it runs in a project's own environment, where doctrine isn't installed."""

import pytest

LIMITS = ("unit_test_seconds", "integration_test_seconds")


def pytest_addoption(parser: pytest.Parser) -> None:
    for name in LIMITS:
        parser.addini(name, f"{name.replace('_', ' ')} (doctrine's rule table)", default="0")


def pytest_configure(config: pytest.Config) -> None:
    """Without pytest-timeout every limit would be a silent no-op."""
    if not config.pluginmanager.hasplugin("timeout"):
        raise pytest.UsageError("doctrine's test limits need pytest-timeout (requirements)")
    config.addinivalue_line(
        "markers", "alone: runs after the parallel run, one at a time (a window, a port)"
    )


def is_unit(item: pytest.Item) -> bool:
    try:
        relative = item.path.relative_to(item.config.invocation_params.dir)
    except ValueError:
        relative = item.path
    return "unit" in relative.parts[:-1]


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    unit, integration = (float(config.getini(name)) for name in LIMITS)
    for item in items:
        seconds = unit if is_unit(item) else integration
        if seconds:
            item.add_marker(pytest.mark.timeout(seconds), append=False)
