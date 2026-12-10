"""Item 84: the time check and test runs took, per item (epic fast, scoped, guaranteed CI, 0.1)."""

from doctrine.domain.governance.durations import Duration, time_spent


def test_time_spent_sums_the_runs_of_each_item_by_kind() -> None:
    runs = [
        Duration(item="7", kind="test", seconds=30.0),
        Duration(item="7", kind="check", seconds=200.0),
        Duration(item="7", kind="check", seconds=100.0),
        Duration(item="8", kind="test", seconds=5.0),
    ]
    assert time_spent(runs) == {"7": {"test": 30.0, "check": 300.0}, "8": {"test": 5.0}}


def test_no_runs_spend_no_time() -> None:
    assert time_spent([]) == {}
