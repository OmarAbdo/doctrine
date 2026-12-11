"""What `doctrine audit mutation` found (mutation-audit.jsonl in the project's state folder): one
line per module, keyed by the module's content, so a long audit resumes where it stopped and a
module that changed since is audited again."""

import hashlib
import json
from pathlib import Path

from doctrine.adapters.storage.state_store import StateStore, now
from doctrine.application.mutation import MutationReport

RESULTS_FILE = "mutation-audit.jsonl"
FINGERPRINT_LENGTH = 16


def fingerprint(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()[:FINGERPRINT_LENGTH]


def results_path(root: Path) -> Path:
    return StateStore(root).folder / RESULTS_FILE


def audited(root: Path) -> dict[tuple[str, str], MutationReport]:
    """The latest result of each (module path, content fingerprint) audited so far."""
    path = results_path(root)
    if not path.exists():
        return {}
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return {
        (row["path"], row["fingerprint"]): MutationReport(
            total=int(row["total"]), survivors=tuple(row["survivors"])
        )
        for row in rows
    }


def record_audit(root: Path, path: str, source: str, report: MutationReport) -> None:
    target = results_path(root)
    target.parent.mkdir(exist_ok=True)
    row = {
        "path": path,
        "fingerprint": fingerprint(source),
        "total": report.total,
        "survivors": list(report.survivors),
        "recorded_at": now(),
    }
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")
