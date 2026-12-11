# Epic: fast, scoped, guaranteed CI

**Branch:** `epic/fast-scoped-ci`, from develop at `7dba6ec` (0.4.1). Items target it (#9).
**Agreed with Omar:** 2026-12-09 and 2026-12-10, after a review of doctrine from the ground up.

## Why

- **Tests run too often.** On an item, `doctrine check` (by hand), the pre-commit hook and CI each run
  the whole suite; in CI the rules and coverage gates run it twice more. Omar counts more than 200
  hours lost to test runs. Hunter's suite takes over 900 s a run.
- **CI isn't guaranteed.** Hunter's gates never ran on Gitea: its workflow calls doctrine's
  reusable workflow, Gitea started no job for it (2 runs in Hunter's history, both skipped), and
  `ship.ps1` merges at once. Doctrine's own gates do run (run 248: every gate on item 82).
- **Doctrine reaches too far.** Its hooks judge every Claude Code session on the PC. Omar wants it
  to govern its own projects and nothing else, so apps like Hunter call Claude freely.

## Goal

Doctrine is fast, governs only its projects, and its CI always runs.

**Measured by:** hours of test runs per item (from item 0.1); every merge into develop has a green
CI run, in doctrine and Hunter; the self-test holds 1 with its new "must pass" cases.

## Phases and items

Each item starts with a failing test or a failing self-test case.

### 0. Measure and the base
- 0.1 Every `doctrine check` and `doctrine test` records its duration; `doctrine stats` sums them.
- 0.2 Self-test "must pass" cases: a false refusal lowers the score.

### 1. The real lock
- 1.1 `doctrine init` writes a whole workflow into the project (one step: `doctrine ci all`), and a
  command updates it in existing projects (decision 1, #7).
- 1.2 `[merge] mode = "auto" | "approval"` in `doctrine.toml`; a merge workflow on Gitea after a
  green run (decision 2, #10, branch `item/66`).
- 1.3 An approval on Gitea re-runs the goalposts gate (#39).
- 1.4 The command policy refuses `tea pulls merge` and merges through Gitea's API (decision 3, #7).
- 1.5 `doctrine item ship`: done, push, pull request; no merge. Replaces `ship.ps1`.
- 1.6 Doctrine notices when CI didn't run on merged work.
- 1.7 Hunter takes the new workflow; `ship.ps1` goes (in Hunter's repository).
- **Omar, by hand:** a required green check on develop in doctrine and Hunter; Gitea as a service
  (#52, after the epic).

### 2. Speed

An item's tests should cost what its change touches, not what the suite holds; the whole suite
runs once per epic (#72, #73, #74). Agreed with Omar on 2026-12-11.

**Measured on doctrine, 2026-12-11** (4 cores, 8 threads):
- The suite ran about 4 times per item: 2 checks by hand, then `doctrine check` and the coverage
  gate in CI. CI took 5 to 10 minutes per item, 1.5 of them building its environment.
- One serial run took 304 s: the 312 unit tests under 1 s together, the 168 integration tests
  the rest. The 40 slowest tests took 80% of it.
- In parallel: 151 s with 4 workers, 121 s with 6, 121 to 140 s with 8; serial runs took 347 to
  467 s on the same afternoon. Every test passed unchanged.

**Done:**
- 2.1 The pre-commit hook skips the suite when the last passing check covered the same files;
  `doctrine hooks install` writes the hook into existing projects and doctrine itself (#29).
- 2.2 `doctrine ci all` runs the tests once, under coverage, for the rules and coverage gates.

**Next, in this order, one item at a time, each released when it speeds up the next:**
- 2.3 Doctrine's own CI runs `doctrine ci all`, so the suite runs once instead of twice; it keeps
  its environment between runs while `requirements/tools.txt` is unchanged. The Gitea runner runs
  at low priority, and everything it starts inherits that.
- 2.4 Parallel tests (pytest-xdist): 4 workers by default, the number set in `doctrine.toml`; a
  marker for tests that must run alone; coverage measured across the workers. Normal priority on
  the PC, where someone waits for the result.
- 2.5 `doctrine test` and `doctrine check` run only the affected tests: pytest-testmon records the
  code each test ran, and doctrine records the files each test read. A test that passed on
  unchanged code doesn't run again, so a check after a green `doctrine test` runs almost none.
  `--full` runs them all; the evidence log says which ran. This loosens a gate: the decision goes
  into `docs/decisions.md` with the item.
- 2.6 An item's CI runs only the affected tests, from a record kept on the runner.
- 2.7 `doctrine item start` refuses a new item while an earlier item's CI is red, unless it is the
  fix. It reads the commit statuses from Gitea with a read-only token Omar creates.
- 2.8 An epic holds at most a set number of items, from `rules.toml`; `doctrine item start`
  refuses the next one.
- 2.9 An epic's pull request into develop, and a release, run the whole suite. When it fails,
  doctrine runs the failing tests on each merge into the epic and names the item that broke them.
- 2.10 A workflow started by hand runs the whole suite on any branch.

**Accepted risk:** a break that selection misses is found by the epic's pull request at the latest.
Small epics (2.8) keep the search short.
**Rejected:** a time budget for the whole suite; a full run after every merge into an epic; a full
run at night.

### 3. Doctrine governs its projects only
- 3.1 Outside a doctrine project nothing is judged; file tools are judged by the file they write.
- 3.2 A project adds MCP tools in its `doctrine.toml`, with Omar's approval.
- 3.3 A project may relax a limit with a written reason and approval (#34).
- 3.4 A heredoc's text written by `cat` or `tee` is data, not commands.
- 3.5 Shell writes to source files follow the item and its scope (decision 4).

### 4. Honest endings
- 4.1 The Stop hook judges the project's state only: unchecked changes at the end of a turn send
  Claude back once. No word lists.

### 5. Mutation
- 5.1 The mutants per pull request and `inheritance_depth` are read from `rules.toml` (#33).
- 5.2 `doctrine audit mutation`: every domain and application module, its own unit tests,
  resumable. Then run on Hunter, and surviving mutants become Hunter items.

### 6. Clean-up
- 6.1 Docs: #5, the phone reasoning in D3 and D13, the missing D23, `docs/history.md`'s bot.
- 6.2 Counts in the docs come from the self-test.
- 6.3 This epic's decisions go into `docs/decisions.md`.

### Before the epic merges
- Gates for the epic's own pull request into develop (#9).

## Out of this epic

- The line stop and the outcome metric (#53, #6): Omar's call.
- `doctrine doctor` for a hook that never runs.
- CI jobs in containers (#8, #52).
- Hunter's evals: a cover-letter judge (Hunter #390), a disliked answer as a case (Hunter #391).
- Red first against large refactors (Hunter #387 to #389).
