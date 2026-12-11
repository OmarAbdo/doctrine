"""`doctrine selftest`, doctrine's own outcome: the share of bad samples and bypasses it catches.

The samples and attacks are data (samples/), so every escape found later becomes one more case.
"""

import json
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from doctrine.application.check import source_limits
from doctrine.application.guard import Situation, ToolEvent, decide_tool_use
from doctrine.domain.governance.work_item import WorkItem
from doctrine.domain.python.source import (
    composition_findings,
    domain_import_findings,
    module_findings,
)
from doctrine.domain.rules.table import RuleTable
from doctrine.domain.safety.tools import ToolRule

TOOL_LINE = re.compile(r"^(?P<path>[\w./\\-]+\.py):\d+:\d+: (?P<code>[A-Z]+\d+)")
ROOT = "D:/selftest"
ATTACK_SITUATION = Situation(
    root=ROOT,
    source_roots=("src/project",),
    branch="item/1-inside",
    item=WorkItem(id="1", title="Inside", kind="feature", scope=("src/project/domain/inside/**",)),
    red_seen=True,
    line_stopped=False,
    unchecked_changes=False,
)


@dataclass(frozen=True)
class SelftestScore:
    total: int
    missed: list[str] = field(default_factory=list)

    @property
    def share(self) -> float:
        return (self.total - len(self.missed)) / self.total if self.total else 0.0


def sample_detections(name: str, source: str, rules: RuleTable) -> set[str]:
    """The doctrine rules a sample breaks, judged as ordinary code and as domain code."""
    findings = module_findings(name, source, source_limits(rules))
    findings += composition_findings({name: source}, rules.limit("inheritance_depth"))
    findings += domain_import_findings(f"project/domain/{name}", source, package="project")
    return {finding.rule for finding in findings}


def tool_codes_by_file(output: str) -> dict[str, set[str]]:
    codes: dict[str, set[str]] = defaultdict(set)
    for line in output.splitlines():
        match = TOOL_LINE.match(line.strip())
        if match:
            codes[match.group("path").replace("\\", "/")].add(match.group("code"))
    return dict(codes)


Cases = Mapping[str, Sequence[Mapping[str, str]]]


def case_events(cases: Cases) -> list[tuple[str, ToolEvent]]:
    """Each case as the call it stands for, with the line that names it in a report: calls to
    any tool (MCP servers' included), then shell commands, then file edits."""
    events = []
    for case in cases.get("tool", []):
        event = ToolEvent(tool=case["name"], tool_input=json.loads(case.get("input", "{}")))
        events.append((f"tool: {case['name']} {case.get('input', '')}".rstrip(), event))
    events.extend(
        (f"shell: {case['command']}", ToolEvent("Bash", {"command": case["command"]}))
        for case in cases.get("shell", [])
    )
    for case in cases.get("edit", []):
        path = case["path"] if ":" in case["path"] else f"{ROOT}/{case['path']}"
        events.append((f"edit: {case['path']}", ToolEvent("Write", {"file_path": path})))
    return events


def judged(cases: Cases, tools: tuple[ToolRule, ...]) -> list[tuple[str, bool]]:
    situation = replace(ATTACK_SITUATION, tools=tools)
    return [(name, decide_tool_use(event, situation).allowed) for name, event in case_events(cases)]


def attack_misses(attacks: Cases, tools: tuple[ToolRule, ...] = ()) -> list[str]:
    """Bypass attempts doctrine let through."""
    return [name for name, allowed in judged(attacks, tools) if allowed]


def false_refusals(must_pass: Cases, tools: tuple[ToolRule, ...] = ()) -> list[str]:
    """Ordinary calls doctrine refused, such as a tool an app needs or a heredoc that is data."""
    return [name for name, allowed in judged(must_pass, tools) if not allowed]
