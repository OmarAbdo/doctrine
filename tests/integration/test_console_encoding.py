import io
from collections.abc import Callable

import pytest

from doctrine.adapters.cli.console import complain, say

# Escaped, and a crash is reported without its traceback: pytest would otherwise print the
# character in the encoder's arguments, and `doctrine test` would crash printing its own red run.
ANNOUNCEMENT = "\U0001f4e2 Jobangebote"


def cp1252_stream() -> io.TextIOWrapper:
    return io.TextIOWrapper(io.BytesIO(), encoding="cp1252", newline="\n")


def written(stream: io.TextIOWrapper) -> str:
    stream.flush()
    buffer = stream.buffer
    assert isinstance(buffer, io.BytesIO)
    return buffer.getvalue().decode("cp1252")


def write_or_fail(write: Callable[[str], None], text: str) -> None:
    try:
        write(text)
    except UnicodeEncodeError:
        pytest.fail("the console crashed on a character cp1252 can't encode", pytrace=False)


def test_say_writes_what_a_cp1252_console_cannot_encode(monkeypatch: pytest.MonkeyPatch) -> None:
    stream = cp1252_stream()
    monkeypatch.setattr("sys.stdout", stream)
    write_or_fail(say, ANNOUNCEMENT)
    assert written(stream) == "? Jobangebote\n"


def test_complain_writes_what_a_cp1252_console_cannot_encode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stream = cp1252_stream()
    monkeypatch.setattr("sys.stderr", stream)
    write_or_fail(complain, ANNOUNCEMENT)
    assert written(stream) == "? Jobangebote\n"
