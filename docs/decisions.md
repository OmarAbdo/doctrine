# Decisions

Each record says what was decided, when and by whom, why, what was rejected, and where it lives.
To change a decision: agree it with Omar, change the code through an item, and record the new
decision here, keeping the old one struck through below it.

## D1. Enforce by machinery; CLAUDE.md is only a map

- **When, who:** 2026-10-21, Omar and Claude, after studying HQ.
- **What:** every rule runs as code: Claude Code hooks, a git hook, CI and branch protection.
  CLAUDE.md files only say where things are and how to work with the refusals.
- **Why:** HQ had written rules, invariants and 394 tests, and still drifted. Advice loses under
  pressure; a refusal doesn't.
- **Rejected:** a better CLAUDE.md, review checklists, "be careful" instructions.
- **Where:** `src/doctrine/adapters/claude/` (hooks), `policy/` (installer, admin settings),
  `.github/workflows/`.

## D2. Admin-owned installation with managed hooks

- **When, who:** 2026-10-21, Claude, approved by Omar.
- **What:** doctrine installs to `C:\Program Files\Doctrine`. Its hooks are set in
  `C:\Program Files\ClaudeCode\managed-settings.json` with `allowManagedHooksOnly`. Both folders
  need administrator rights to change, and Claude never runs elevated (the `elevation` rule).
- **Why:** a rule Claude can edit is a suggestion. Admin-owned files are out of its reach.
- **Rejected:** a separate Windows account for Claude (Omar: not needed; admin ownership is
  enough); hooks in user settings (Claude could edit those).

## D3. Approvals only for loosening; overrides only by approving a pull request

- **When, who:** 2026-10-21, Omar.
- **What:** tightening a limit, adding tests or adding eval cases is free. Loosening anything
  (limits, exceptions, the outcome, an AI task's minimum, a judge turned plain, eval labels, guarded
  files) waits for Omar's approval of that exact commit. There is no override in chat, no
  environment switch and no `--force`.
- **Why:** Omar is busy and automates to save time ("that's exactly why I'm automating stuff"), so
  approvals must be rare and small enough to read in full. A chat override would be the leak the
  framework exists to close.
- **Where:** `domain/governance/goalposts.py`, `adapters/cli/gates/ci_commands.py`.

## D4. A bot account does all of Claude's GitHub work

- **Replaced by D22:** GitHub suspended the account on 2026-10-27.
- **When, who:** 2026-10-21, Omar created `OmarAbdosBot`.
- **What:** commits, pushes and pull requests are made as the bot, through a token in the admin
  settings' environment (`GH_TOKEN`, with a git credential helper). The bot is a write
  collaborator; only Omar approves.
- **Why:** GitHub doesn't let an author approve their own pull request. With Claude working as
  Omar, his approval couldn't count.

## D5. The repository is public

- **When, who:** 2026-10-21, Omar.
- **What:** `OmarAbdo/doctrine` is public.
- **Why:** GitHub Free gives branch protection to public repositories only, and doctrine's main
  must be protected: it is what every PC installs.
- **Consequence:** a private project on GitHub Free can't have a protected main (docs/roadmap.md).

## D6. Main is protected and pull requests merge themselves

- **What:** main needs a pull request, the `self` check, and one approval (Omar's) on the latest
  commit. Stale approvals are dismissed, admins included, history linear, no force pushes. When
  every gate passes, `merge.yml` squash-merges with the repository's own token. Claude never merges
  (the `github-admin` rule).
- **Why:** the merge is decided by checks on the committed result and Omar's approval, not by the
  session that wrote the code.

## D7. Doctrine updates itself from protected main

- **When, who:** 2026-10-22 (#6, #16), Claude, approved by Omar.
- **What:** the "Doctrine update" scheduled task (SYSTEM, every 30 minutes and at startup)
  downloads main's head and builds a new release folder. The release's self-test must catch
  everything before the admin settings switch to it. Each new release installs itself with its own
  installer code.
- **Why:** Omar shouldn't have to run an admin installer after every merge. Since main only
  changes with Omar's approval, installing it is safe.
- **Rejected:** re-running the installer by hand (it's now only needed to change the bot token).

## D8. One rule table for every language

- **When, who:** 2026-10-21, Omar ("one place, not Python and TS in different places").
- **What:** `rules/rules.toml` holds every limit, ban and naming rule once. Each language profile
  turns it into its tools' settings, so no tool config can drift from it.
- **Limits:** set by Omar on 2026-10-21. Functions ≤ 40 lines, complexity ≤ 7, nesting ≤ 2,
  parameters ≤ 4, files ≤ 300 lines, folders ≤ 10 modules, names of real words.

## D9. TypeScript gets its own doctrine later

- **When, who:** 2026-10-22, Omar: "make it in its own doctrine later so that we can finish
  everything with python nicely".
- **What:** this repository is Python only. The rule table is what a TypeScript doctrine would
  share.

## D10. Tests come first, and CI proves it

- **What:** a feature, fix or restore item can't change source code before a failing test was
  recorded (`doctrine test` while red). In CI, every new test must fail on the base branch's code
  (the `red-first` gate runs them in a git worktree of the base).
- **Why:** a test written after the code tends to test what the code does, not what it should do.
  The recorded red run alone could be gamed, so CI checks again on the committed result.
- **Where:** `application/guard.py`, `adapters/cli/gates/red_first.py`.

## D11. Hexagonal architecture, with test kinds per layer

- **What:** each service has `domain` (standard library only), `application` (uses the domain and
  ports) and `adapters` (the outside world). Domain and application modules need a unit test;
  adapters need an integration test. Inheritance from project classes is limited to one level,
  interfaces to five methods.
- **Why:** HQ's one-folder layout made every change's reach unknowable. With layers, a change's
  blast radius is visible in its imports.

## D12. An outcome metric with a line stop

- **What:** every project names one number it exists to move, with a command that computes it
  from real data and a stop value. When `doctrine metric record` falls under the stop value, only
  `restore` items may change code until it recovers. The line arms at launch: until a recorded
  value has reached the stop value, nothing stops it (2026-10-22, #46). A project that hasn't
  shipped measures 0 and would otherwise stop its own line on its first record.
- **Why:** HQ shipped 95 commits while its number fell to 0. Activity is not progress.
- **Doctrine's own metric:** the share of bad samples and bypass attempts its self-test catches
  (it stops below 1).

## D13. Small pull requests, built in

- **When, who:** 2026-10-22 (#19), Omar asked for it to be built in.
- **What:** an item may change at most 400 lines (added plus removed) and 15 files. A
  line-ending-only change counts for nothing (#29).
- **Why:** a small pull request gets a real review; a big one gets skimmed and approved.

## D14. Every pull request says what changed, why, the proof, and what is not verified

- **When:** 2026-10-22 (#20).
- **What:** the `description` gate refuses a pull request without those four sections filled in.
  Placeholders and HTML comments count as empty.
- **Why:** "honest reports". The "Not verified" section is where unproven claims have to go,
  instead of into a summary that says everything works.

## D15. Honest claims at the end of a turn

- **Replaced by D27:** the word list missed claims in other languages and was a guess.

- **What:** when Claude's final message claims success ("fixed", "verified", "passes") while the
  changes since the last passing `doctrine check` are unchecked, the Stop hook sends it back to
  work. After three refusals in a row the turn may end, and the override is recorded as evidence.
- **Why:** an unverified "it works" is how HQ's reports drifted from reality. The limit of three
  keeps a session from being trapped in a loop.

## D16. Evals: recorded per version, gated in CI, judges scored against Omar's labels

- **When:** 2026-10-22 (#10, #22, #25, #27, #30–#33, #36).
- **What:**
  - An AI task's prompt and eval set are fingerprinted (content digests that ignore CRLF).
  - A change to either needs a recorded run on the new version that holds the task's minimum.
  - A lower score than before on the same eval set waits for Omar.
  - A judge is scored by the lower of two rates: the share of Omar's passes it passes, and the
    share of his fails it fails.
- **Why:** this is Hamel's loop. Look at real outputs, label them, measure every change, and trust
  a judge only as far as it agrees with the human. Plain accuracy flatters a judge that passes
  everything when most outputs pass.
- **Rejected:** re-running tasks in CI (it needs a paid API, and tools never cost money); AI
  summaries of traces on the labelling page (Omar does the judging).

## D17. Mutation testing on changed domain and application code

- **When:** 2026-10-22 (#11, #23, #35).
- **What:** up to 30 mutants, spread over the changed lines, each run against the unit tests in a
  copy of the project. At least 70% must be caught.
- **Why:** coverage shows a line ran; a caught mutant shows a test would notice the line being
  wrong.
- **Rejected:** mutating adapters (their integration tests are too slow); mutating everything
  (minutes per pull request matter).

## D18. Tools never cost money

- **Who:** Omar (a standing rule across his projects).
- **What:** no paid APIs, tiers or budgets. Local or free only: pinned open-source tools with
  hashed downloads, GitHub Free, GitHub Actions on a public repository.

## D19. Work items are the unit of change

- **What:**
  - Every change starts with `doctrine item start`, with a kind, a title and a scope. The file
    lives in `work/`, and the branch is `item/<id>-<title>`.
  - Item numbers are unique across all branches.
  - Edits outside the scope are refused.
  - `work/` and `metrics/` are written by doctrine commands only.
  - Evidence (test runs, checks, overrides) goes to `.doctrine/evidence.jsonl`.
- **Why:** one item, one reviewable purpose. It also tells a session with no memory exactly what
  it may touch.

## D20. Line endings: LF everywhere, and endings don't count

- **When, who:** 2026-10-22, Omar chose this over an approval exception (#29, #37).
- **What:** `.gitattributes` stores text with LF (batch files keep CRLF). The size gate ignores
  carriage returns at line ends.
- **Rejected:** letting oversized items through with an approval. That would have created an
  exception path for a problem that could be solved without one.

## D21. A project's dependencies are locked with hashes and its tools run in its own environment

- **When, who:** 2026-10-22, Claude, after Hunter's thread found that a project couldn't import
  any third-party package (#45, #47).
- **What:** `doctrine deps lock` writes `requirements.lock` (exact versions, every published
  file's sha256). With a lock, doctrine builds `.venv` from its pinned tools plus the lock and runs
  every tool and command there. The project itself isn't installed into it: its code comes from the
  import path, so mutants and the red-first worktree test the copy they are meant to test.
- **Why:** tools must import what the project imports, and the packages must be exactly what was
  reviewed.
- **Rejected:** `pip install -e .` into the environment (it would point mutants and red-first at
  the real project, not their copy); unhashed installs (a supply-chain hole doctrine closes for
  its own tools).

## D22. Claude works as a GitHub App, not as a second account

- **Replaced by D25:** the App was never set up, and every update kept the suspended bot's token.
- **When, who:** 2026-10-31, Claude, for Omar's decision, after GitHub suspended `OmarAbdosBot` and
  its replacement `EUVBOT` on 2026-10-27. This replaces D4's account.
- **What:** a private GitHub App owned by `OmarAbdo`, with repository permissions only (no
  `administration`, so branch protection stays out of its reach). Its pull requests come from
  `<slug>[bot]`, so Omar's approval still counts. Tokens last an hour and a scheduled task renews
  them.
- **Why:** an account was the wrong shape. The terms allow one free machine account per person, and
  GitHub's automated detection suspended about 192,000 accounts on 2026-10-27 alone, as "Fraud and
  Scams" in its EU statements of reasons. A young, token-only account fits that profile, and a
  second one lasted eight minutes. GitHub says Apps work "without needing to sign in a user or
  create a service account".
- **Rejected:** a third account (against the terms, and the same shape); working as Omar (it puts
  his real account at risk, and he couldn't approve his own pull requests).

## D23. A project may relax a limit, with a written reason and its approver's sign-off

- **When, who:** 2026-11-23, Omar (#34); built in step 3.3 of the fast, scoped, guaranteed CI
  epic.
- **What:** doctrine's limits stay strict by default. A project may relax one in its own
  `doctrine.toml`, with the reason next to the number
  (`parameters = { max = 6, reason = "..." }`); the goalposts gate holds it until the project's
  approver accepts the pull request. A looser number without a reason is refused. The review
  limits (`item_lines`, `item_files`, `epic_items`) are never relaxed.
- **Why:** most people never change a default, so doctrine starts strict; but a strict tool with no
  way out gets dropped by real teams (old code, a framework's deep inheritance, a math function
  with six inputs). This way every exception is visible, explained and signed off.
- **Rejected:** relaxing doctrine's own table, which loosens a limit for every project.
- **Where:** `domain/rules/table.py` (`tighten`), `domain/governance/contract.py`,
  `domain/governance/goalposts.py`.

## D24. Each test has a time limit; a whole test run has none

- **When, who:** 2026-12-05, Omar, after Hunter's tests had to be cut by about 200 s so coverage
  would fit a 900 s cap on the whole run.
- **What:** `unit_test_seconds` (5) and `integration_test_seconds` (60) in the rule table, applied
  to each test, fixtures included, through pytest-timeout. pytest and coverage runs have no cap of
  their own; the other tools keep 900 s.
- **Why:** the cap was there to stop a hung test, and a cap on the whole run punished a growing
  suite, which is what a healthy project has. Measured on 2026-12-05: Hunter's slowest unit test
  took 0.02 s and its slowest integration test 13.5 s; doctrine's slowest took 12 s.
- **Rejected:** a higher cap on the whole run (the wall comes back); running only the affected
  tests (worth doing later, but much bigger).
- **Where:** `rules/rules.toml`, `adapters/tools/subprocess_runner.py`,
  `adapters/tools/plugins/doctrine_test_limits.py`.

## D25. Gitea holds the work; GitHub gets only releases, pushed as Omar

- **When, who:** 2026-12-07, Omar, after both bot accounts stayed suspended and the GitHub App was
  never set up. This replaces D22, and D4's bot for good.
- **What:** item branches and their pull requests live on Gitea, where Claude is the user
  `claude` and Omar approves. They merge into `develop`. A release fast-forwards `main` to
  `develop`, and only then does GitHub get `main` and the release tag. On GitHub, Claude's git and
  `gh` use Omar's own logins: the admin settings give Claude no token and no bot name.
- **Why:** GitHub suspends young token-only accounts, and gives no reason or appeal that answers.
  One push per release, with no pull requests or API calls, looks like one person working, which
  is what it is. Approval no longer needs a second GitHub account, because it happens on Gitea.
- **Rejected:** a third bot account (against the terms, same shape); finishing the GitHub App
  (more machinery to keep alive, for traffic GitHub doesn't need to see); a `develop` branch on
  GitHub (a second copy nobody reviews there).
- **Where:** `policy/doctrine-release.psm1` (the empty env), `policy/install.ps1`.

## D26. The tool hook judges the shell, the file tools and MCP tools, not every tool

- **When, who:** 2026-12-09, Omar, after Hunter's scoring broke: its `claude -p` calls answer
  through Claude Code's `StructuredOutput` tool, which the tool table didn't name, so every call
  was refused once 0.4.0 matched every tool.
- **What:** PreToolUse matches `Bash|PowerShell|Edit|Write|MultiEdit|NotebookEdit|mcp__.*`.
  Unlisted MCP tools are still refused.
- **Why:** the danger the `*` matcher (#1) closed came from MCP servers, which anyone can add and
  which can write anywhere. Refusing Claude Code's own new tools until someone lists them broke
  apps that call Claude, and started a Python process for every Read.
- **Rejected:** `*` with `StructuredOutput` added to the table (the next new tool breaks the same
  way); skipping every session outside a project (a development session started elsewhere would
  escape).
- **Cost:** a future built-in Claude Code tool that writes files isn't judged until it's added to
  the matcher. Built-in tools are few and their changes are announced.
- **Where:** `policy/managed-settings.template.json`, `rules/tools.toml`.

## D27. The Stop hook judges the project's state, not the words of the last message

- **When, who:** 2026-12-10, Omar (decision 6 in the review of doctrine), replacing D15.
- **What:** when files changed since the last passing `doctrine check`, the end of a turn sends
  Claude back once, whatever its message says: to run the check, or to end saying plainly what
  isn't verified. The second time (Claude Code marks it `stop_hook_active`) the turn ends, and the
  ending is recorded as evidence.
- **Why:** D15 looked for twelve English words of success. "اشتغل وكله تمام" passed, and Omar
  found any word or phrase test a matter of chance. The state is certain.
- **Rejected:** looking for a "Not verified" section (still words); blocking until the check
  passes (a turn that only asks a question would be trapped).
- **Cost:** one more round in a turn that ends with unchecked changes.
- **Where:** `application/guard.py` (`decide_stop`), `adapters/claude/stop_gate.py`.

## D28. Doctrine governs its own projects, not everything Claude Code does on the PC

- **When, who:** 2026-12-10, Omar (decision 5 in the review of doctrine).
- **What:** a call is judged in the project around the session's folder; a file tool in the
  project around the file it writes. Outside any doctrine project only doctrine's own installed
  files are protected: the command policy's other rules, unknown MCP tools and the tools the table
  refuses all pass.
- **Why:** Omar: doctrine's control belongs on its projects, so apps like Hunter and Agency
  Scanner, which call Claude from folders of their own, run freely. Judging file tools by their
  target keeps a session started elsewhere from changing a project without its rules.
- **Rejected:** skipping every session outside a project, files included (D26 rejected it: a
  session started elsewhere would escape).
- **Cost:** outside a project, force pushes, credential reads and merges through gh or tea pass;
  a shell command from outside that writes into a project is caught only by CI.
- **Where:** `domain/safety/command_policy.py`, `application/guard.py`, `adapters/claude/hooks.py`.

## D29. A project chooses who merges an item: CI, or the approver

- **When, who:** 2026-12-10, Omar (decision 2 in the review of doctrine; #10).
- **What:** `[merge] mode` in `doctrine.toml`, `approval` by default. In `auto`, a CI job after
  the gates squash-merges an item's pull request through Gitea's API at the commit the gates
  passed on. Epics and releases are always merged by Omar.
- **Why:** Omar reviews some projects closely and lets others run; one setting switches between
  the two without changing doctrine.
- **How it stays safe:** turning auto on is a goalpost; the job runs the base branch's code and
  reads the base's mode, never the pull request's, because its token can write.
- **Cost:** in auto, Gitea's branch rule must not require an approval, so a change merges unseen
  once its gates pass.
- **Where:** `domain/governance/merging.py`, `adapters/cli/gates/merge_gate.py`, the `merge` job
  in `.github/workflows/self.yml`.

## D30. An item runs the tests its change affects; the whole suite runs once per epic

- **When, who:** 2026-12-11, Omar, after measuring doctrine's suite (the epic's speed plan, #72,
  #73, #74).
- **What:** `doctrine test` and `doctrine check` run only the tests whose code changed since they
  last ran (pytest-testmon records the code each test runs). `--full` runs them all. The evidence
  log says which. A release's rules gate always runs them all.
- **Why:** each item ran the whole suite about four times, so every item's wait grew with every
  test ever written. Omar refused that growth: an item's tests should cost what its change
  touches.
- **Accepted risk:** a break the selection misses is found later, at the latest by the whole run
  of an epic's pull request or a release. Small epics keep that search short.
- **Rejected:** a time budget for the whole suite; a full run after every merge into an epic; a
  full run at night.
- **Replaces:** D24's rejection of running only the affected tests.
- **Where:** `adapters/tools/subprocess_runner.py` (`Selecting`),
  `adapters/cli/commands/check_commands.py`, `adapters/cli/gates/all_gates.py`.

## D31. Claude never merges on Gitea

- **When, who:** 2026-12-10, Omar (decision 3 in the review of doctrine).
- **What:** the command policy's `forge-admin` rule refuses Claude's merges on Gitea: `tea pulls
  merge`, and the API's `pulls/<n>/merge` through curl or `tea api`, as well as Gitea's admin
  commands and its settings (branch protection, collaborators, webhooks, keys). A merge happens
  through the pipeline: CI's `merge` job in auto mode (D29), or Omar.
- **Why:** an assistant that merges its own work has no gate left. Gitea gave Claude a second way
  to merge that GitHub's rules didn't cover.
- **Where:** `domain/safety/command_policy.py` (`forge-admin`), `docs/enforcement.md`.

## D32. Shell writes to source files follow the item and its scope

- **When, who:** 2026-12-10, Omar (decision 4 in the review of doctrine); built in #91.
- **What:** a shell command that writes files and names a source file is judged like an edit of
  it: an active item, its scope, and a feature's or fix's red run. Only the commands of a line that
  write are judged, and text that `cat`, `tee` or `git commit` only write down is not.
- **Why:** the file tools enforced the item, its scope and red-first; `sed -i`, a redirection or a
  script did the same change without any of them.
- **Cost:** a command that reads a source file and writes elsewhere (`grep x src/a.py > out`) is
  judged as a write of it; a script run from a file (`python script.py`) isn't seen.
- **Where:** `domain/safety/command_policy.py` (`written_sources`), `application/guard.py`.

## D33. Each test process gets one CPU core; a run inside the tests gets one worker

- **When, who:** 2026-12-14, Omar's design, after tests crashed on their time limits under load.
- **What:** every process doctrine starts to run tests is pinned to one CPU core, and everything
  it starts inherits the pin; `PYTHON_CPU_COUNT=1` makes code that sizes its pools by the CPU
  count see one. A run on the PC takes the even logical cores and CI the odd ones. A doctrine run
  started inside a test uses one worker; the two tests that check parallel runs switch that off.
- **Why:** tests that check a sample project started 4 workers of their own inside a suite on 4
  workers, with CI on the same PC: up to 20 processes on 8 threads, and tests past their limits.
  Confining the environment fixes it for every test, a project's own parallel code included,
  without anyone having to notice or mark anything; doctrine projects are built autonomously.
- **Rejected:** a lower priority for CI (#103; it made CI's tests slower, so they tripped their
  limits); raising the time limits 3 times (it hides the cause); a shared worker budget for the PC
  (more machinery than the cores alone need).
- **Cost:** a test that measures real speed-up from parallel code sees none.
- **Where:** `adapters/tools/plugins/doctrine_cores.py`, `adapters/tools/subprocess_runner.py`
  (`cores_for_tests`), `adapters/storage/project_files.py` (`one_worker_inside_tests`).
