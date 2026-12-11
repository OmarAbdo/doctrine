"""The end of a turn: unchecked changes send Claude back once, to run `doctrine check` or to say
plainly what isn't verified (Omar's decision 6, 2026-12-10).

The second time the turn may end: Claude Code marks that call `stop_hook_active`, and the ending
is recorded as evidence, so a session is never trapped and the record still shows it.
"""

from pathlib import Path
from typing import Any

from doctrine.adapters.claude.situation import situation_for
from doctrine.adapters.storage.evidence_log import EvidenceLog
from doctrine.adapters.storage.project_files import find_root
from doctrine.application.guard import decide_stop


def stop_refusal(event: dict[str, Any]) -> str | None:
    """Why the turn may not end yet, or None when it may."""
    cwd = Path(event.get("cwd") or ".")
    decision = decide_stop(situation_for(cwd))
    root = find_root(cwd)
    if root is None or decision.allowed:
        return None
    if event.get("stop_hook_active"):
        EvidenceLog(root).record("stop", "overridden", detail=decision.reason)
        return None
    return decision.reason
