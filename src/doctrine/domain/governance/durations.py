"""How long check and test runs took, per item: the time an item cost in waiting."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Duration:
    item: str
    kind: str  # check or test
    seconds: float


def time_spent(runs: list[Duration]) -> dict[str, dict[str, float]]:
    """Seconds of recorded runs, by item and then by kind."""
    spent: dict[str, dict[str, float]] = {}
    for run in runs:
        kinds = spent.setdefault(run.item, {})
        kinds[run.kind] = kinds.get(run.kind, 0.0) + run.seconds
    return spent
