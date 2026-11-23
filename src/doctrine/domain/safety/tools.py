"""How each tool Claude Code may call is judged. A tool no entry names is refused.

The shell and file tools come first and can't be overridden. Every other tool, MCP servers' tools
included, is named in rules/tools.toml, which changes only with Omar's approval.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import Any

JUDGES = frozenset({"shell", "edit", "allow", "refuse"})


@dataclass(frozen=True)
class ToolRule:
    """`shell` judges the command, `edit` the paths in the named inputs, `refuse` gives a reason."""

    names: tuple[str, ...]
    judge: str
    paths: tuple[str, ...] = ()
    reason: str = ""

    def matches(self, tool: str) -> bool:
        return any(fnmatchcase(tool, name) for name in self.names)


BUILT_IN = (
    ToolRule(names=("Bash", "PowerShell"), judge="shell"),
    ToolRule(names=("Edit", "Write", "MultiEdit"), judge="edit", paths=("file_path",)),
    ToolRule(names=("NotebookEdit",), judge="edit", paths=("notebook_path",)),
)


def parse_tool_rule(entry: Mapping[str, Any]) -> ToolRule:
    if entry.get("judge") not in JUDGES:
        raise ValueError(f"a tool's judge is one of {sorted(JUDGES)}, not {entry.get('judge')!r}")
    return ToolRule(
        names=tuple(entry.get("names", ())),
        judge=entry["judge"],
        paths=tuple(entry.get("paths", ())),
        reason=str(entry.get("reason", "")),
    )


def parse_tool_table(data: Mapping[str, Any]) -> tuple[ToolRule, ...]:
    return tuple(parse_tool_rule(entry) for entry in data.get("tool", []))


def rule_for(table: Sequence[ToolRule], tool: str) -> ToolRule | None:
    """The first entry that names the tool, the built-in ones before the table's."""
    return next((rule for rule in (*BUILT_IN, *table) if rule.matches(tool)), None)
