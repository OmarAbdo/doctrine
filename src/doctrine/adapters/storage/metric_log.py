"""The outcome metric's history (metrics/outcome.jsonl), committed with the project, and how long
check and test runs took (durations.jsonl in the project's state folder), kept on this computer.

Durations stay out of the evidence log on purpose: a release that doesn't know them must still
read the evidence, or every hook it runs fails and refuses (found on 2026-12-10)."""

import json
from pathlib import Path

from doctrine.adapters.storage.state_store import StateStore, now
from doctrine.domain.governance.durations import Duration

METRIC_FILE = Path("metrics") / "outcome.jsonl"
DURATIONS_FILE = "durations.jsonl"


def metric_values(root: Path) -> list[float]:
    """Every recorded value, oldest first."""
    path = root / METRIC_FILE
    if not path.exists():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [float(json.loads(line)["value"]) for line in lines]


def latest_metric(root: Path) -> float | None:
    values = metric_values(root)
    return values[-1] if values else None


def append_metric(root: Path, value: float, recorded_at: str) -> None:
    path = root / METRIC_FILE
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"recorded_at": recorded_at, "value": value}) + "\n")


def record_duration(root: Path, kind: str, seconds: float) -> None:
    """One run's duration, under the active item (or none)."""
    store = StateStore(root)
    path = store.folder / DURATIONS_FILE
    path.parent.mkdir(exist_ok=True)
    run = {"item": store.active_item() or "", "kind": kind, "seconds": round(seconds, 1)}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({**run, "recorded_at": now()}) + "\n")


def durations(root: Path) -> list[Duration]:
    path = StateStore(root).folder / DURATIONS_FILE
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return [Duration(str(row["item"]), str(row["kind"]), float(row["seconds"])) for row in rows]
