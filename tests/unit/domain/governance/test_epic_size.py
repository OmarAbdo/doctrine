"""Epic fast, scoped, guaranteed CI, step 2.8 (decision D30): the whole suite runs once per epic,
so a break the selection missed is searched among the epic's items. A cap on items per epic keeps
that search short."""

from doctrine.domain.governance.work_item import epic_full


def test_an_epic_below_its_cap_takes_another_item() -> None:
    assert epic_full("epic/speed", items=9, limit=10) is None


def test_an_epic_at_its_cap_takes_no_more() -> None:
    problem = epic_full("epic/speed", items=10, limit=10)
    assert problem is not None
    assert "epic/speed" in problem
    assert "10" in problem


def test_a_branch_that_is_no_epic_has_no_cap() -> None:
    assert epic_full("develop", items=50, limit=10) is None
