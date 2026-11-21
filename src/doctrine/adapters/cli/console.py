"""Output for the command line: plain lines on stdout, problems on stderr."""

import sys
from pathlib import Path
from typing import TextIO

from doctrine.adapters.storage.project_files import Project, find_root

OUTPUT_LIMIT = 4000


def write_line(stream: TextIO, text: str) -> None:
    """A character the console can't encode becomes "?" instead of crashing the command."""
    encoding = stream.encoding or "utf-8"
    line = text.rstrip() + "\n"
    stream.write(line.encode(encoding, "replace").decode(encoding))


def say(text: str) -> None:
    write_line(sys.stdout, text)


def complain(text: str) -> None:
    write_line(sys.stderr, text)


def shorten(text: str) -> str:
    return text if len(text) <= OUTPUT_LIMIT else text[:OUTPUT_LIMIT] + "\n... (cut)"


class NoProjectError(RuntimeError):
    def __init__(self, folder: Path) -> None:
        super().__init__(
            f"{folder} is not inside a doctrine project (no doctrine.toml); "
            "start one with `doctrine init`"
        )


def load_project(cwd: Path) -> Project:
    root = find_root(cwd)
    if root is None:
        raise NoProjectError(cwd)
    return Project.load(root)
