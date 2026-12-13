"""The decisions behind Claude Code's hooks: may this tool call run, and may this turn end?"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from doctrine.domain.safety.command_policy import (
    CommandContext,
    judge_command,
    written_sources,
)
from doctrine.domain.safety.protected import is_protected
from doctrine.domain.safety.tools import ToolRule, rule_for
from doctrine.domain.governance.work_item import WorkItem

TEST_ROOT = "tests/"
COMMAND_OWNED = ("work/", "metrics/")


@dataclass(frozen=True)
class ToolEvent:
    tool: str
    tool_input: Mapping[str, Any]

    @property
    def file_path(self) -> str:
        return str(self.tool_input.get("file_path") or self.tool_input.get("notebook_path") or "")


@dataclass(frozen=True)
class Situation:
    """What the guard knows about the moment: the project (None outside one) and its state."""

    root: str | None
    source_roots: tuple[str, ...]
    branch: str
    item: WorkItem | None
    red_seen: bool
    line_stopped: bool
    unchecked_changes: bool
    tools: tuple[ToolRule, ...] = ()

    def relative(self, path: str) -> str | None:
        if self.root is None:
            return None
        root, target = self.root.replace("\\", "/").rstrip("/") + "/", path.replace("\\", "/")
        if not target.lower().startswith(root.lower()):
            return None
        return target[len(root) :]

    def is_source(self, relative_path: str) -> bool:
        inside = any(
            relative_path.startswith(source.rstrip("/") + "/") for source in self.source_roots
        )
        return inside and not relative_path.startswith(TEST_ROOT)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""


ALLOW = Decision(allowed=True)


def refuse(reason: str) -> Decision:
    return Decision(allowed=False, reason=reason)


def item_refusal(relative: str, situation: Situation) -> str | None:
    """Why the active item may not change this project file, or None when it may."""
    item = situation.item
    if item is None:
        return "No active work item. Start one with `doctrine item start` before editing."
    if situation.line_stopped and item.kind != "restore":
        return (
            "The line is stopped: the outcome metric fell under its stop value. "
            "Only a restore item may change code until it recovers."
        )
    if not item.covers(relative):
        return (
            f"{relative} is outside item {item.id}'s scope {list(item.scope)}. "
            "Finish this item, or start one whose scope covers it."
        )
    if item.red_first and situation.is_source(relative) and not situation.red_seen:
        return (
            f"Item {item.id} is a {item.kind}: write a failing test first and run "
            "`doctrine test` so the red run is recorded."
        )
    return None


def decide_edit(path: str, situation: Situation) -> Decision:
    relative = situation.relative(path)
    if is_protected(path, relative):
        return refuse("doctrine's own files change only through an approved pull request.")
    if relative is None:
        return ALLOW
    if relative.startswith(COMMAND_OWNED):
        return refuse(
            f"{relative} is written by doctrine commands only "
            "(`doctrine item`, `doctrine metric record`)."
        )
    reason = item_refusal(relative, situation)
    return ALLOW if reason is None else refuse(reason)


def decide_command(event: ToolEvent, situation: Situation) -> Decision:
    command = str(event.tool_input.get("command", ""))
    verdict = judge_command(
        command,
        CommandContext(current_branch=situation.branch, in_project=situation.root is not None),
    )
    if not verdict.allowed:
        return Decision(allowed=False, reason=verdict.reason)
    reason = shell_write_refusal(command, situation)
    return ALLOW if reason is None else refuse(f"Refused (shell-write): {reason}")


def shell_write_refusal(command: str, situation: Situation) -> str | None:
    """Decision 4: a command that writes files and names a source file is judged like an edit of
    that file: the active item, its scope, and a feature's or fix's red run."""
    if situation.root is None:
        return None
    written = written_sources(command, situation.source_roots)
    reasons = (item_refusal(path, situation) for path in written if situation.is_source(path))
    return next((reason for reason in reasons if reason), None)


def decide_paths(event: ToolEvent, rule: ToolRule, situation: Situation) -> Decision:
    """Every path the call names is judged as an edit; the first refusal wins."""
    paths = [str(event.tool_input.get(key) or "") for key in rule.paths] or [""]
    decisions = (decide_edit(path, situation) for path in paths)
    return next((decision for decision in decisions if not decision.allowed), ALLOW)


def decide_tool_use(event: ToolEvent, situation: Situation) -> Decision:
    rule = rule_for(situation.tools, event.tool)
    if situation.root is None and (rule is None or rule.judge == "refuse"):
        return ALLOW  # outside a doctrine project, tools are the session's own business (D28)
    if rule is None:
        return refuse(
            f"doctrine doesn't know the tool {event.tool}. It runs once rules/tools.toml names it "
            "and says how to judge it, through a pull request Omar approves."
        )
    if rule.judge == "shell":
        return decide_command(event, situation)
    if rule.judge == "edit":
        return decide_paths(event, rule, situation)
    return refuse(rule.reason) if rule.judge == "refuse" else ALLOW


def decide_stop(situation: Situation) -> Decision:
    """The project's state decides, not the words of the last message (Omar's decision 6): a
    word list missed claims in other languages and caught honest ones."""
    if situation.root is None or not situation.unchecked_changes:
        return ALLOW
    return refuse(
        "Files changed since the last passing `doctrine check`. Run `doctrine check`, or end "
        "the turn saying plainly what isn't verified."
    )
