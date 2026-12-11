"""`doctrine stats`: what each item cost in waiting for check and test runs."""

from pathlib import Path

from doctrine.adapters.cli.console import load_project, say
from doctrine.adapters.storage.metric_log import durations
from doctrine.domain.governance.durations import time_spent

SECONDS_PER_MINUTE = 60


def minutes(seconds: float) -> str:
    return f"{seconds / SECONDS_PER_MINUTE:.1f} min"


def stats_command(cwd: Path) -> int:
    """The time check and test runs took, per item: what each item cost in waiting."""
    spent = time_spent(durations(load_project(cwd).root))
    if not spent:
        say("No timed runs yet: check and test runs record their duration from now on.")
        return 0
    for item, kinds in spent.items():
        parts = ", ".join(f"{kind} {minutes(seconds)}" for kind, seconds in sorted(kinds.items()))
        say(f"item {item or '(none)'}: {minutes(sum(kinds.values()))} ({parts})")
    say(f"all items: {minutes(sum(sum(kinds.values()) for kinds in spent.values()))}")
    return 0
