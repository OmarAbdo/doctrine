"""The `doctrine` command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from doctrine.adapters.claude.hooks import HANDLERS, run_hook
from doctrine.adapters.cli.commands import (
    check_commands,
    deps_command,
    eval_command,
    init_command,
    label_command,
    item_commands,
    release_command,
    selftest_command,
    ship_command,
    stats_command,
)
from doctrine.adapters.cli.gates import (
    all_gates,
    ci_commands,
    coverage_gate,
    description_gate,
    eval_gate,
    merge_gate,
    mutation_gate,
    release_gate,
)
from doctrine.adapters.cli.console import NoProjectError, complain
from doctrine.domain.governance.work_item import KINDS

Handler = Callable[[argparse.Namespace], int]


def work_parsers(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    check = commands.add_parser("check", help="run every rule on every service")
    check.add_argument("--full", action="store_true", help="every test, not only the affected")
    commands.add_parser("precommit", help="the pre-commit hook: check, unless already checked")
    test = commands.add_parser("test", help="run the tests and record the run as evidence")
    test.add_argument("paths", nargs="*")
    test.add_argument("--full", action="store_true", help="every test, not only the affected")
    item = commands.add_parser("item", help="the one change in progress").add_subparsers(
        dest="action", required=True
    )
    start = item.add_parser("start")
    start.add_argument("--kind", choices=sorted(KINDS), required=True)
    start.add_argument("--title", required=True)
    start.add_argument("--scope", nargs="+", required=True)
    item.add_parser("show")
    widen = item.add_parser("scope", help="widen the active item's scope")
    widen.add_argument("patterns", nargs="+")
    resume = item.add_parser("resume", help="go on with a finished item after review feedback")
    resume.add_argument("id")
    item.add_parser("done")
    ship = item.add_parser("ship", help="done, push, and the pull request; never merged")
    ship.add_argument("--body", type=Path, required=True, help="the description, in Markdown")
    ship.add_argument("--base", default="develop", help="the branch it merges into")
    metric = commands.add_parser("metric").add_subparsers(dest="action", required=True)
    metric.add_parser("record")
    commands.add_parser("selftest", help="the share of bad samples and bypasses doctrine catches")
    commands.add_parser("stats", help="the time check and test runs took, per item")
    init = commands.add_parser("init", help="start a doctrine project in this folder")
    init.add_argument("--name", required=True)
    init.add_argument("--approver", required=True)
    commands.add_parser("githook", help="install the pre-commit hook in this project")
    commands.add_parser("workflow", help="rewrite this project's CI for the installed doctrine")


def eval_parsers(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    evals = commands.add_parser("eval", help="AI tasks on their eval sets").add_subparsers(
        dest="action", required=True
    )
    run = evals.add_parser("run", help="run an AI task on its eval set and record its score")
    run.add_argument("task")
    label = evals.add_parser("label", help="label traces pass or fail for a judge, in the browser")
    label.add_argument("task")
    label.add_argument("--traces", type=Path, required=True)
    deps = commands.add_parser("deps", help="the project's dependencies").add_subparsers(
        dest="action", required=True
    )
    deps.add_parser("lock", help="resolve pyproject.toml's dependencies into requirements.lock")
    release = commands.add_parser("release", help="the project's releases").add_subparsers(
        dest="action", required=True
    )
    release.add_parser("publish", help="send Gitea's merged main and its tag to GitHub")
    audit = commands.add_parser("audit", help="checks over all the code, not one change")
    audit.add_subparsers(dest="action", required=True).add_parser(
        "mutation", help="every mutant of the domain and application code; resumes"
    )


def ci_parsers(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    gates = commands.add_parser("ci", help="checks CI runs on a pull request")
    gates.add_argument(
        "gate",
        choices=[
            "all",
            "goalposts",
            "scope",
            "red-first",
            "coverage",
            "mutation",
            "description",
            "evals",
            "merge",
        ],
    )
    gates.add_argument("--base", required=True)
    hook = commands.add_parser("hook", help="Claude Code hook entry point (event JSON on stdin)")
    hook.add_argument("event", choices=sorted(HANDLERS))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="doctrine")
    commands = root.add_subparsers(dest="command", required=True)
    work_parsers(commands)
    eval_parsers(commands)
    ci_parsers(commands)
    return root


def selection(arguments: argparse.Namespace) -> str:
    """Which tests a check or test run runs: the affected ones, or all with --full (D30)."""
    return "full" if arguments.full else "affected"


def commands_without_actions(cwd: Path) -> dict[str, Handler]:
    return {
        "check": lambda args: check_commands.check_command(cwd, selection=selection(args)),
        "precommit": lambda _: check_commands.precommit_command(cwd),
        "test": lambda args: check_commands.test_command(cwd, args.paths, selection(args)),
        "hook": lambda args: run_hook(args.event),
        "selftest": lambda _: selftest_command.selftest_command(),
        "stats": lambda _: stats_command.stats_command(cwd),
        "init": lambda args: init_command.init_command(cwd, args.name, args.approver),
        "githook": lambda _: init_command.githook_command(cwd),
        "workflow": lambda _: init_command.workflow_command(cwd),
    }


def dispatch(arguments: argparse.Namespace, cwd: Path) -> int:
    simple = commands_without_actions(cwd)
    if arguments.command in simple:
        return simple[arguments.command](arguments)
    actions: dict[tuple[str, str], Handler] = {
        ("item", "start"): lambda arg: item_commands.item_start(
            cwd, arg.kind, arg.title, arg.scope
        ),
        ("item", "show"): lambda _: item_commands.item_show(cwd),
        ("item", "scope"): lambda args: item_commands.item_scope(cwd, args.patterns),
        ("item", "resume"): lambda args: item_commands.item_resume(cwd, args.id),
        ("item", "done"): lambda _: item_commands.item_done(cwd),
        ("item", "ship"): lambda args: ship_command.item_ship(cwd, args.body, args.base),
        ("metric", "record"): lambda _: item_commands.metric_record(cwd),
        ("eval", "run"): lambda args: eval_command.eval_run(cwd, args.task),
        ("deps", "lock"): lambda _: deps_command.deps_lock(cwd),
        ("release", "publish"): lambda _: release_command.publish_command(cwd),
        ("eval", "label"): lambda args: label_command.eval_label(cwd, args.task, args.traces),
        ("ci", "all"): lambda args: all_gates.all_command(cwd, args.base),
        ("ci", "goalposts"): lambda args: ci_commands.goalposts_command(cwd, args.base),
        ("ci", "scope"): lambda args: release_gate.scope_command(cwd, args.base),
        ("ci", "red-first"): lambda args: ci_commands.red_first_command(cwd, args.base),
        ("ci", "coverage"): lambda args: coverage_gate.coverage_command(cwd, args.base),
        ("ci", "description"): lambda _: description_gate.description_command(),
        ("ci", "evals"): lambda args: eval_gate.evals_command(cwd, args.base),
        ("ci", "mutation"): lambda args: mutation_gate.mutation_command(cwd, args.base),
        ("ci", "merge"): lambda _: merge_gate.merge_command(cwd),
        ("audit", "mutation"): lambda _: mutation_gate.audit_command(cwd),
    }
    action = str(getattr(arguments, "action", None) or getattr(arguments, "gate", ""))
    return actions[(str(arguments.command), action)](arguments)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = parser().parse_args(argv)
    try:
        return dispatch(arguments, Path.cwd())
    except NoProjectError as error:
        complain(str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
