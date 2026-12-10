"""2026-12-10: an entry with a field the installed release didn't know made every hook fail, so
every tool call was refused. A newer release may add fields; an older one must still read them."""

import hashlib
import json

from doctrine.domain.governance.evidence import Evidence, first_broken_link

STORED = {
    "kind": "test",
    "outcome": "red",
    "item": "84",
    "recorded_at": "2026-12-10T02:29:49Z",
    "detail": "tests/unit",
    "previous": "",
    "seconds": "17.0",
}


def sealed(fields: dict[str, str]) -> dict[str, str]:
    canonical = json.dumps(fields, sort_keys=True, ensure_ascii=False)
    return {**fields, "digest": hashlib.sha256(canonical.encode("utf-8")).hexdigest()}


def test_an_entry_with_an_unknown_field_is_read_and_its_seal_holds() -> None:
    entry = Evidence.from_stored(sealed(STORED))
    assert entry.outcome == "red"
    assert first_broken_link([entry]) is None


def test_editing_the_unknown_field_still_breaks_the_seal() -> None:
    stored = {**sealed(STORED), "seconds": "1.0"}
    assert first_broken_link([Evidence.from_stored(stored)]) == 0


def test_the_unknown_field_is_written_back_as_it_was() -> None:
    stored = sealed(STORED)
    assert Evidence.from_stored(stored).as_dict() == stored
