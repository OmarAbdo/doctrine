# Working in a doctrine project

This page is for whoever changes a project: Claude, or Omar by hand. Every step below is enforced
(see docs/enforcement.md). The commands are the way through.

## The life of a change

**1. Start an item.**

```
doctrine item start --kind feature --title "Search by city" --scope "src/jobs/search/**" "src/jobs/domain/city.py"
```

- **Kind:**
  - `feature`, `fix`, `restore`: must start with a failing test.
  - `refactor`: changes structure, not behaviour.
  - `chore`: tooling, docs.
  - `restore` is the only kind allowed while the line is stopped.
- **Scope:** the files and folders the item may change, as glob patterns. `tests/**`, `work/**`
  and `metrics/**` are always in scope, so a recorded metric rides along in whichever item is
  open (#59). A pattern may not start with `*`: name a folder or a file.
- **What it does:** writes `work/<id>-<title>.toml`, creates and switches to
  `item/<id>-<title>`, and records the item as active in `.doctrine/state.json`. The id is unique
  across all local and remote branches.

- **Widening it:** when the item needs a file its scope misses, `doctrine item scope <patterns>`
  widens it, and the work file's diff shows the change in the pull request. Nothing else may
  write `work/`.

**2. Red first** (feature, fix, restore). Write the test, then run `doctrine test` (pass test
paths to run only those). It must fail, and that red run is recorded as evidence. Until then,
edits to source code are refused. Put each item's tests in their own test file: two items
appending to the same file will conflict.

**3. Write the code.** After every edit, the file is formatted and linted, and problems come back
at once. Fix them before moving on.

**4. Check.** `doctrine check` runs every rule and every tool on every service. Don't say anything
works until it has passed. The Stop hook sends unproven claims back.

A service's tests run on 4 worker processes at once (pytest-xdist), in the check and in a
`doctrine test` without paths; `doctrine test <paths>` runs them one at a time. A service sets
its own number with `test_workers` in its `[[services]]` entry; 1 runs one test at a time. A test
that can't share the PC with others (a window, a browser, a port) is marked `@pytest.mark.alone`:
it runs after the parallel run, one at a time. Every test process runs on one CPU core and sees one
CPU, whatever its code starts (D33).

They run only the tests whose code changed since they last ran (pytest-testmon keeps the record
in `.testmondata`), so a check right after a green `doctrine test` runs almost none. doctrine also
records the non-Python project files each test opens (`.doctrine/reads/`), and reruns a test when
one of them changes. `--full` runs
every test, in `doctrine check --full` and `doctrine test --full`; a release always does (D30).
In CI, an item's coverage gate does the same with the record the runner keeps from main's last
run; an epic's pull request, and a run without a record, run every test.

**5. Finish.** Commit on the item branch, then run `doctrine item done`. It refuses while a
feature or fix has no recorded red run, while the last check didn't pass, or when a test went red
after it. Then push and open a pull request:

```
git push -u origin HEAD
gh pr create --title "<the item's title>" --body-file body.md
```

Or in one step: `doctrine item ship --body body.md` (`--base` defaults to develop). It refuses a
description without its four sections, runs `doctrine item done`, pushes the item's branch, and
opens the pull request on Gitea with `GITEA_TOKEN`, or else with Claude's own Gitea token
(`~/.config/gitea-claude/token`, never shown); without either, it says where to open it.
It never merges.

**6. The pull request.** The body needs four sections, each filled in:

```
## What changed
## Why
## Proof
## Not verified
```

"Proof" is the failing-first test, the check, a real run. "Not verified" says what none of that
proves. Write "Nothing" only when everything ran. CI runs the gates (docs/enforcement.md). When
they pass and Omar approves the commit, it merges itself. Claude never merges.

**Who merges: `[merge] mode`.** In `doctrine.toml`:

```toml
[merge]
mode = "approval"   # or "auto"
```

- **approval** (the default): Omar merges each pull request by hand.
- **auto:** on Gitea, CI's `merge` job squash-merges an item's pull request once every gate
  passed on its latest commit (`doctrine ci merge`). An epic into develop, and develop into main,
  are still merged by Omar.
- Turning auto on needs Omar's approval (the goalposts gate); turning it off is free.
- In auto, the branch rule must require the `self` check and no approval, or Gitea refuses the
  merge and the job says why.

**7. Review feedback.** `doctrine item resume <id>` switches back to the item's branch and makes it
active again. Change, check and `doctrine item done` again, then push to the same branch.

**The whole suite, by hand.** To run every test on any branch, start the `full-suite` workflow
on Gitea (Actions, "Run workflow"). It runs `doctrine check --full`.

## Epics

Larger work can gather its items on an epic branch, so develop changes less often (#9). The
epic's plan lives in `docs/epics/`.

1. An `epic/<name>` branch is made from develop.
2. Each item starts on the epic (`git switch epic/<name>`, then `doctrine item start`) and its
   pull request targets the epic. The gates compare it with the epic, so they judge that item
   alone, and Omar approves it as usual.
3. When the epic is complete, its pull request into develop passes the scope gate as an epic:
   each item passed it on the way in. Every other gate runs again on the whole epic.
4. Releases go on as before: develop into main.

An epic gathers at most `epic_items` items (10, in the rule table): its whole suite runs once,
on its pull request into develop, and a break found there is searched among its items (D30).
`doctrine item start` on a full epic refuses the next item. When the epic's whole run fails, the
coverage gate runs the failing tests on each merge into the epic, oldest first, and names the first
where they fail: the item that broke them.

## Size

An item changes at most 400 lines (added plus removed) and 15 files. A change of line endings only
doesn't count. When the work is bigger, split it into items that each make sense and merge on
their own: first the domain, then the adapter, then the command.

## The outcome metric and the line stop

- **What:** `doctrine.toml` names the project's outcome (`[outcome]`): the metric, the command that
  computes it from real data and prints one number, the baseline, and `stop_below`.
- **How:** `doctrine metric record` runs the command and appends the value to
  `metrics/outcome.jsonl`.
- **The stop value** is `baseline × stop_below`. When the latest value falls under it, the line is
  stopped, and only `restore` items may change code until a recorded value recovers. The session
  brief says so at the start of every session.
- **Before launch** the line can't stop. A project that hasn't shipped honestly measures 0, so
  the line arms only once a recorded value has reached the stop value. Record from the first item
  anyway: the history shows when the project launched.
- **First item of a new project:** agree the metric with Omar and define it.

## Dependencies

- **What:** third-party packages go in `pyproject.toml` `[project] dependencies`, then run
  `doctrine deps lock`. It resolves them with pip and writes `requirements.lock`: every package,
  transitive ones included, at an exact version with the sha256 of every published file. Commit both
  files together.
- **How they're used:** with a lock present, doctrine builds `.venv` from its own pinned tools plus
  the lock (`--require-hashes`) and runs every tool there: check, test, coverage, red-first and
  mutants. The outcome and AI task commands run with that Python when they start with `python`, and
  `src/` is on their import path. The environment is rebuilt by itself when a lock changes; never
  `pip install` into it by hand, because CI builds it from the lock alone.
- **Why hashed:** a project's packages are as much a supply-chain risk as doctrine's own tools.

## AI tasks

A prompt change needs a measured score. See docs/evals.md:

```
doctrine eval run <task>                          # after changing a prompt or eval set
doctrine eval label <judge> --traces traces.jsonl # Omar labels real outputs for a judge
```

## Commands

| Command | What it does |
|---|---|
| `doctrine init --name "..." --approver OmarAbdo` | A new project from the template, with its git hook |
| `doctrine githook` | Installs the pre-commit hook in an existing project that has none (#29) |
| `doctrine item start / show / done / resume <id>` | The item lifecycle |
| `doctrine item scope <patterns>` | Widens the active item's scope |
| `doctrine test [paths]` | Runs the tests and records the run (red or green) as evidence |
| `doctrine check` | Every rule on every service |
| `doctrine stats` | The time check and test runs took, per item (`.doctrine/durations.jsonl`, kept apart from the evidence log so older releases still read it) |
| `doctrine precommit` | What the pre-commit hook runs: the check, skipped when the last passing one judged exactly the files being committed |
| `doctrine metric record` | Records the outcome metric |
| `doctrine deps lock` | Locks `pyproject.toml`'s dependencies into `requirements.lock` |
| `doctrine eval run <task>` | Runs an AI task on its eval set and records the score |
| `doctrine eval label <judge> --traces <file>` | Opens the labelling page |
| `doctrine selftest` | The share of bad samples and bypasses doctrine catches |
| `doctrine ci <gate> --base <ref>` | The CI gates (scope, red-first, coverage, mutation, description, evals, goalposts) |
| `doctrine hook <event>` | Claude Code's hook entry point (not for people) |

## When doctrine refuses

A refusal says why and what to do instead: do that. If a refusal is wrong, it's a bug in doctrine.
Stop and tell Omar. The fix goes through an item in doctrine's repository, like #7 and #17 did.
Never work around it.
