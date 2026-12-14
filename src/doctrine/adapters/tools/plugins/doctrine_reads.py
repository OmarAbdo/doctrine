"""The pytest plugin doctrine loads with test selection (`-p doctrine_reads`): it records the
non-Python project files each test opens, with their sha256, into .doctrine/reads/ (D30, step 2.5).
pytest-testmon sees only the Python code a test runs; this lets a change to a rule table, a
template or a sample rerun the tests that read it. It imports nothing of doctrine."""

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path.cwd().resolve()
RECORD = ROOT / ".doctrine" / "reads"
SKIPPED = (".git", ".doctrine", ".venv", "__pycache__", ".pytest_cache", ".mypy_cache")
CURRENT: list[str] = []
READS: dict[str, set[str]] = {}


def project_file(opened: object) -> str | None:
    """The project-relative path of a non-Python file under the project, else None."""
    if not isinstance(opened, (str, os.PathLike)):
        return None
    path = Path(os.fsdecode(opened))
    path = (path if path.is_absolute() else ROOT / path).resolve()
    if not path.is_relative_to(ROOT) or path.suffix in {".py", ".pyc"} or not path.is_file():
        return None
    relative = path.relative_to(ROOT)
    return None if relative.parts[0] in SKIPPED else relative.as_posix()


def audit(event: str, arguments: tuple[object, ...]) -> None:
    if event == "open" and CURRENT and arguments:
        relative = project_file(arguments[0])
        if relative:
            READS.setdefault(CURRENT[0], set()).add(relative)


sys.addaudithook(audit)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item: pytest.Item, nextitem: pytest.Item | None) -> object:
    del nextitem
    CURRENT[:] = [item.nodeid]
    yield
    CURRENT.clear()


def pytest_unconfigure(config: pytest.Config) -> None:
    """This process's reads, written down with each file's content hash at the end of its run."""
    del config
    if not READS:
        return
    RECORD.mkdir(parents=True, exist_ok=True)
    record = {
        test: {path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}
        for test, paths in READS.items()
    }
    (RECORD / f"{os.getpid()}.json").write_text(json.dumps(record), encoding="utf-8")
