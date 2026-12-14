"""The non-Python files each test read (written by the doctrine_reads pytest plugin into
.doctrine/reads/), and the tests whose files changed since (D30, step 2.5): pytest-testmon reruns a
test when its Python code changes, this when a file it reads does."""

import hashlib
import json
from pathlib import Path

RECORD = Path(".doctrine") / "reads"


def recorded_reads(root: Path) -> dict[str, dict[str, str]]:
    """Each test's files and their hashes; the newest record of a test wins."""
    folder = root / RECORD
    reads: dict[str, dict[str, str]] = {}
    for record in sorted(folder.glob("*.json"), key=lambda path: path.stat().st_mtime):
        reads.update(json.loads(record.read_text(encoding="utf-8")))
    return reads


def stale_tests(root: Path) -> list[str]:
    """The tests that read a file whose content changed, or which is gone, since they ran."""
    return [
        test
        for test, files in sorted(recorded_reads(root).items())
        if any(changed(root / path, digest) for path, digest in files.items())
    ]


def changed(path: Path, digest: str) -> bool:
    return not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest
