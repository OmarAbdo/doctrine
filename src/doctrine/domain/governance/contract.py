"""A project's contract (doctrine.toml): outcome metric, services and its own stricter limits."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from doctrine.domain.evals.task import AiTask, ai_task_problems, parse_ai_task
from doctrine.domain.safety.tools import ToolRule, parse_tool_rule

PROFILES = frozenset({"python", "typescript"})
ARCHITECTURES = frozenset({"hexagonal", "layered"})
DEFAULT_STOP_BELOW = 0.8
# Who merges an item once its gates pass: CI by itself, or the approver (decision 2, #10).
MERGE_MODES = frozenset({"auto", "approval"})


class ContractError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Outcome:
    metric: str
    command: tuple[str, ...]
    baseline: float
    stop_below: float = DEFAULT_STOP_BELOW

    @property
    def stop_value(self) -> float:
        return self.baseline * self.stop_below

    def launched(self, values: Sequence[float]) -> bool:
        """A project that hasn't shipped honestly measures 0; it has launched once a recorded
        value reached the stop value."""
        return any(value >= self.stop_value for value in values)

    def line_stopped(self, values: Sequence[float]) -> bool:
        """The recorded values, oldest first: after launch, the latest fell under the stop value."""
        return self.launched(values) and values[-1] < self.stop_value


@dataclass(frozen=True)
class Service:
    name: str
    path: str
    profile: str
    architecture: str
    tests: str = "tests"
    test_workers: int = 4  # processes the suite runs on at once; 1 runs one test at a time

    @property
    def package(self) -> str:
        return self.path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


@dataclass(frozen=True)
class Contract:
    name: str
    doctrine_version: str
    approver: str
    outcome: Outcome
    services: tuple[Service, ...]
    limits: Mapping[str, int] = field(default_factory=dict)
    limit_reasons: Mapping[str, str] = field(default_factory=dict)  # why a limit is relaxed
    exceptions: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    ai_tasks: tuple[AiTask, ...] = ()
    merge_mode: str = "approval"
    tools: tuple[ToolRule, ...] = ()  # judged after doctrine's own table, never before it

    def allowed(self, kind: str) -> tuple[str, ...]:
        return self.exceptions.get(kind, ())


def missing(section: Mapping[str, Any], prefix: str, keys: tuple[str, ...]) -> list[str]:
    return [f"{prefix}.{key} is missing" for key in keys if key not in section]


def service_problems(services: list[Mapping[str, Any]]) -> list[str]:
    if not services:
        return ["at least one service is needed"]
    problems = []
    for service in services:
        name = service.get("name", "?")
        problems += missing(service, f"service {name}", ("name", "path", "profile", "architecture"))
        if service.get("profile", "python") not in PROFILES:
            problems.append(f"service {name}: unknown profile {service['profile']}")
        if service.get("architecture", "hexagonal") not in ARCHITECTURES:
            problems.append(f"service {name}: unknown architecture {service['architecture']}")
        workers = service.get("test_workers", 1)
        if type(workers) is not int or workers < 1:
            problems.append(f"service {name}: test_workers must be a whole number from 1")
    return problems


def contract_problems(data: Mapping[str, Any]) -> list[str]:
    problems = missing(data.get("project", {}), "project", ("name", "doctrine_version", "approver"))
    problems += missing(data.get("outcome", {}), "outcome", ("metric", "command", "baseline"))
    problems += [problem for task in data.get("ai_tasks", []) for problem in ai_task_problems(task)]
    if merge_mode(data) not in MERGE_MODES:
        problems.append(f"merge.mode must be one of {sorted(MERGE_MODES)}")
    problems += [
        f"limits.{name} needs a max or a min"
        for name, entry in data.get("limits", {}).items()
        if isinstance(entry, Mapping) and not {"max", "min"} & set(entry)
    ]
    return problems + service_problems(data.get("services", []))


def merge_mode(data: Mapping[str, Any]) -> str:
    return str(data.get("merge", {}).get("mode", "approval"))


def parse_outcome(section: Mapping[str, Any]) -> Outcome:
    return Outcome(
        metric=section["metric"],
        command=tuple(section["command"]),
        baseline=float(section["baseline"]),
        stop_below=float(section.get("stop_below", DEFAULT_STOP_BELOW)),
    )


def limit_value(entry: Any) -> int:
    """A limit is a number, or a table with its bound and the reason it is relaxed (#34)."""
    if isinstance(entry, Mapping):
        return int(entry.get("max", entry.get("min", 0)))
    return int(entry)


def limit_reasons(section: Mapping[str, Any]) -> dict[str, str]:
    return {
        name: str(entry.get("reason", "")).strip()
        for name, entry in section.items()
        if isinstance(entry, Mapping) and str(entry.get("reason", "")).strip()
    }


def parse_contract(data: Mapping[str, Any]) -> Contract:
    problems = contract_problems(data)
    if problems:
        raise ContractError(problems)
    return Contract(
        name=data["project"]["name"],
        doctrine_version=data["project"]["doctrine_version"],
        approver=data["project"]["approver"],
        outcome=parse_outcome(data["outcome"]),
        services=tuple(Service(**service) for service in data["services"]),
        limits={name: limit_value(entry) for name, entry in data.get("limits", {}).items()},
        limit_reasons=limit_reasons(data.get("limits", {})),
        exceptions={kind: tuple(entries) for kind, entries in data.get("allow", {}).items()},
        ai_tasks=tuple(parse_ai_task(task) for task in data.get("ai_tasks", [])),
        merge_mode=merge_mode(data),
        tools=tuple(parse_tool_rule(entry) for entry in data.get("tools", [])),
    )
