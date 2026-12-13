"""`doctrine item start|show|done` and `doctrine metric record`: one change at a time."""

import json
import subprocess
from pathlib import Path

from doctrine.adapters.cli.console import complain, load_project, say
from doctrine.adapters.storage.metric_log import append_metric, metric_values
from doctrine.adapters.storage.project_files import Project
from doctrine.adapters.storage.evidence_log import EvidenceLog
from doctrine.adapters.storage.state_store import StateStore, now
from doctrine.adapters.tools.git_repository import GitRepository
from doctrine.adapters.tools.project_environment import project_command
from doctrine.domain.governance.evidence import item_not_ready
from doctrine.domain.governance.work_item import (
    WorkItem,
    epic_full,
    parse_work_item,
    scope_problem,
)

METRIC_TIMEOUT_SECONDS = 600


def item_toml(item: WorkItem) -> str:
    scope = ", ".join(json.dumps(pattern) for pattern in item.scope)
    return (
        f"id = {json.dumps(item.id)}\ntitle = {json.dumps(item.title)}\n"
        f"kind = {json.dumps(item.kind)}\nscope = [{scope}]\n"
    )


def write_item(project: Project, item: WorkItem) -> None:
    (project.root / "work").mkdir(exist_ok=True)
    path = project.root / "work" / f"{item.id}-{item.slug}.toml"
    path.write_text(item_toml(item), encoding="utf-8", newline="\n")


def item_scope(cwd: Path, patterns: list[str]) -> int:
    """The one way to widen the active item: the work file's diff shows it in the pull request."""
    project = load_project(cwd)
    item_id = StateStore(project.root).active_item()
    item = project.work_item(item_id) if item_id else None
    if item is None:
        complain("No active item: start one with `doctrine item start`.")
        return 1
    problem = scope_problem(tuple(patterns))
    if problem:
        complain(f"{problem}.")
        return 1
    added = [pattern for pattern in patterns if pattern not in item.scope]
    wider = WorkItem(id=item.id, title=item.title, kind=item.kind, scope=(*item.scope, *added))
    write_item(project, wider)
    EvidenceLog(project.root).record("item", "scope widened", detail=", ".join(added))
    say(f"Item {item.id}'s scope: {list(wider.scope)}.")
    return 0


def next_item_id(project: Project) -> str:
    """One more than any item in work/ or on any branch, so parallel items never share a number."""
    on_branches = GitRepository(project.root).highest_item_number()
    return str(max(int(project.next_item_id()), on_branches + 1))


def epic_full_problem(project: Project) -> str | None:
    """On an epic branch: whether it already holds the rule table's epic_items, counted as the
    work items added since it left develop."""
    git = GitRepository(project.root)
    branch = git.git("branch", "--show-current").strip()
    if not branch.startswith("epic/"):
        return None
    bases = git.git("branch", "--all", "--format=%(refname:short)").split()
    base = next((name for name in ("origin/develop", "develop") if name in bases), None)
    if base is None:
        return None
    added = git.git("diff", "--name-only", "--diff-filter=A", f"{base}...HEAD", "--", "work/")
    return epic_full(branch, len(added.splitlines()), project.rules.limit("epic_items"))


def item_start(cwd: Path, kind: str, title: str, scope: list[str]) -> int:
    project = load_project(cwd)
    state = StateStore(project.root)
    if state.active_item():
        complain(
            f"Item {state.active_item()} is still active: finish it with `doctrine item done`."
        )
        return 1
    full = epic_full_problem(project)
    if full:
        complain(full)
        return 1
    item = parse_work_item(
        {"id": next_item_id(project), "title": title, "kind": kind, "scope": scope}
    )
    write_item(project, item)
    GitRepository(project.root).create_branch(item.branch)
    state.update(item=item.id, unchecked=False, stop_blocks=0)
    EvidenceLog(project.root).record("item", "started", detail=f"{item.kind}: {item.title}")
    say(f"Item {item.id} started on branch {item.branch}.")
    if item.red_first:
        say("Write a failing test first, then run `doctrine test` to record the red run.")
    return 0


def item_branch(git: GitRepository, item_id: str) -> str | None:
    """The item's branch, local or on the remote, as `git switch` takes it."""
    for name in git.git("branch", "--all", "--format=%(refname:short)").splitlines():
        local = name.removeprefix("origin/")
        if local.startswith(f"item/{item_id}-"):
            return local
    return None


def item_resume(cwd: Path, item_id: str) -> int:
    """Review feedback on a finished item: the same item goes on, on its own branch."""
    project = load_project(cwd)
    state = StateStore(project.root)
    if state.active_item():
        complain(f"Item {state.active_item()} is active: finish it with `doctrine item done`.")
        return 1
    git = GitRepository(project.root)
    branch = item_branch(git, item_id)
    if branch is None:
        complain(f"Item {item_id} has no branch here or on the remote.")
        return 1
    git.git("switch", branch)
    state.update(item=item_id, unchecked=False, stop_blocks=0)
    EvidenceLog(project.root).record("item", "resumed")
    say(f"Item {item_id} resumed on {branch}. Finish it again with `doctrine item done`.")
    return 0


def item_show(cwd: Path) -> int:
    project = load_project(cwd)
    item_id = StateStore(project.root).active_item()
    item = project.work_item(item_id) if item_id else None
    say(
        f"Item {item.id}: {item.title} ({item.kind}), scope {list(item.scope)}"
        if item
        else "No active item."
    )
    return 0


def item_done(cwd: Path) -> int:
    project = load_project(cwd)
    state = StateStore(project.root)
    item_id = state.active_item()
    item = project.work_item(item_id) if item_id else None
    if item is None:
        complain("No active item.")
        return 1
    if state.unchecked_changes():
        complain("Changes since the last passing `doctrine check`: run it first.")
        return 1
    log = EvidenceLog(project.root)
    reason = item_not_ready(log.entries(), item.id, red_first=item.red_first)
    if reason:
        complain(f"Item {item.id} isn't done: {reason}.")
        return 1
    log.record("item", "done")
    state.update(item=None)
    say(f"Item {item.id} is done here. Push {item.branch} and open a pull request; CI decides.")
    return 0


def metric_record(cwd: Path) -> int:
    project = load_project(cwd)
    outcome = project.contract.outcome
    command, environment = project_command(project, outcome.command)
    finished = subprocess.run(
        command,
        cwd=project.root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=METRIC_TIMEOUT_SECONDS,
        check=False,
    )
    lines = finished.stdout.strip().splitlines()
    if finished.returncode != 0 or not lines:
        complain(f"The metric command failed: {finished.stderr.strip()[:500]}")
        return 1
    value = float(lines[-1])
    append_metric(project.root, value, now())
    EvidenceLog(project.root).record("metric", f"{value:g}", detail=outcome.metric)
    values = metric_values(project.root)
    stopped = " LINE STOPPED." if outcome.line_stopped(values) else ""
    if not outcome.launched(values):
        stopped = f" Not launched: the line arms once a value reaches {outcome.stop_value:g}."
    say(f"{outcome.metric}: {value:g} (stops below {outcome.stop_value:g}).{stopped}")
    return 0
