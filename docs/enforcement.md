# Enforcement: what is enforced, where, and what a refusal means

Doctrine enforces its rules in four places. Each one catches what the one before it can't, so no
single gap lets a change through.

| Where | When it runs | What it judges | Who can loosen it |
|---|---|---|---|
| Claude Code hooks (admin settings) | On every tool call and turn of every session on the PC | The session's actions | Nobody without admin rights; Claude never runs elevated |
| The git `pre-commit` hook | On every commit | `doctrine check` on the working tree | Nobody: `--no-verify` and `core.hooksPath` are refused |
| CI (`self.yml` for doctrine, `project-gates.yml` for projects) | On every pull request | The committed result | Nobody: it runs on GitHub |
| Branch protection and `merge.yml` | On merge | Gates passed and Omar approved this exact commit | Omar only |

## 1. Claude Code hooks

**Where:** `C:\Program Files\ClaudeCode\managed-settings.json` (admin-owned,
`allowManagedHooksOnly`) runs `python -I -m doctrine hook <event>` from the current release.
**Code:** `src/doctrine/adapters/claude/` and `src/doctrine/application/guard.py`.
**Where it applies (D28):** a call is judged in the project around the session's folder, and a
file tool in the project around the file it writes. Outside any doctrine project nothing is judged
but doctrine's own installed files, so apps that call Claude (Hunter's `claude -p`) and other work
on the PC run freely.

| Event | What it does |
|---|---|
| SessionStart | Tells Claude the project, branch, outcome metric, line state, active item and the two core rules |
| Any hook that fails | PreToolUse refuses the call and names the error. PostToolUse sends the error back to Claude. Stop and SessionStart report it and let the session go on, so a broken hook never traps it (#3) |
| PreToolUse on Bash/PowerShell | Judges each command of the line on its own (split on `;`, `&&`, `\|\|`, `\|` and newlines) against the command policy below. A heredoc fed to a shell or an interpreter is judged as commands; one that `cat`, `tee`, `git commit` or `git tag` only writes down is data |
| PreToolUse on Edit/Write/MultiEdit/NotebookEdit | Refuses edits to protected files, to `work/` and `metrics/`, without an active item, outside the item's scope, to source code before the red run of a feature/fix/restore, and to anything but restore items while the line is stopped |
| PreToolUse on MCP tools (`mcp__*`) | Judges each by [rules/tools.toml](../rules/tools.toml): like an edit on the paths it names (the filesystem MCP server's writes), allowed (tools that read, or work on the web), or refused with a reason (GitHub MCP writes). An MCP tool the table doesn't name is refused until an approved pull request adds it (#1), to the table or to the project's own `doctrine.toml` (`[[tools]]`, same fields), which is judged after the table and can't override it; the goalposts gate holds a project's added tool until its approver signs off. Claude Code's own other tools (Read, Grep, StructuredOutput and the like) don't reach the hook (D26) |
| PostToolUse on file edits, MCP writes included | Formats the file, lints it with the project's rules, and runs doctrine's own source rules on service code; problems go back to Claude at once |
| Stop | Sends Claude back once when files changed since the last passing `doctrine check`, whatever its message says: run the check, or end saying what isn't verified. The second time the turn ends and that is recorded (D27) |

### The command policy (`domain/safety/command_policy.py`)

| Rule | Refuses | Do instead |
|---|---|---|
| skip-hooks | `--no-verify`, `-n` on commit, hook-skipping env | Fix what the hooks report |
| hooks-path | Changing `core.hooksPath` | Same |
| force-push | `push --force`, `-f`, `+ref` | `--force-with-lease` on your item branch |
| github-admin | `gh pr merge`, repository edits, secrets, and `gh api` calls on branch protection, rulesets, collaborators, Actions permissions, webhooks or keys (reads included) | Open a pull request; settings are Omar's |
| forge-admin | Merges on Gitea (`tea pulls merge`, the API's `pulls/<n>/merge`, through curl or `tea api`), `gitea admin` and Gitea's other admin commands, and API calls on branch protection, collaborators, webhooks, keys or `/admin/` (#8; merges since 2026-12-10, decision 3) | Open a pull request; merging and Gitea's settings are the pipeline's and Omar's |
| credentials | `gh auth token/login/switch`, `git credential`, Windows credential store | Work with the account you were given |
| elevation | `runas`, `sudo`, `-Verb RunAs` | Ask Omar |
| doctrine-override | Any `DOCTRINE_*=` variable | Doctrine has no off switch |
| push-main (in a project) | Pushing to main or master | Push the item branch; a release merged on Gitea goes to GitHub with `doctrine release publish` |
| main-branch (in a project) | Committing on main; pushing from main (tags only are fine) | Start an item |
| protected-path | A write (redirect, copy, move, delete, `Set-Content`...) that names a protected path; stream redirections like `2>&1` are not writes | Change it through an approved pull request |
| command-owned (in a project) | A shell write to a work item (`work/<n>-*.toml`) or to `metrics/outcome.jsonl` | `doctrine item scope <patterns>` widens the active item; `doctrine metric record` records the outcome |
| shell-write (in a project) | A command that writes files (`sed -i`, a redirection, a script fed to `python -`) and names a source file is judged like an edit of it: refused without an active item, outside its scope, or in a feature or fix before its red run (decision 4). Text that `cat`, `tee` or `git commit` only write down is not judged | Start an item, widen its scope, or record the red run first |

### Protected files (`domain/safety/protected.py`)

- **Anywhere:** `C:\Program Files\Doctrine`, `C:\Program Files\ClaudeCode`, `.claude/settings*`,
  `C:\Gitea` (Gitea's database and app.ini).
- **At a project's root:** `.doctrine/` (state and evidence), `.git/hooks`,
  `.github/workflows/doctrine*`, `CODEOWNERS`, and `evals/<task>/results.jsonl` (recorded eval
  runs, written only by `doctrine eval run`).
- **Written by commands only, by file tools and by the shell (#59):** `work/` (`doctrine item`) and `metrics/`
  (`doctrine metric record`).

## 2. The git hook

`doctrine init` installs `.git/hooks/pre-commit`, which runs `doctrine precommit`: `doctrine check`,
unless the last passing check judged exactly the files this commit holds (and nothing was edited
since), so a check by hand and the commit don't run the suite twice. The hooks folder is
protected, and skipping it is refused.

## 3. CI gates

**Where:** doctrine itself runs `.github/workflows/self.yml`. A project's
`.github/workflows/doctrine.yml` calls doctrine's reusable `project-gates.yml`, pinned to a release
tag. **Code:** `src/doctrine/adapters/cli/gates/`.

**Platforms:** the gates run on GitHub Actions and on Gitea Actions (#7). Gitea Actions fills
GitHub's variables and event file, so only the approver's reviews are read differently: from
Gitea's API when `GITEA_ACTIONS` is `true`, with the run's token in `GITHUB_TOKEN` or `GH_TOKEN`.
Gitea reads `.github/workflows/` when a repository has no `.gitea/workflows/`. A Gitea runner
has to be registered for any of it to run.

| Gate | Command | Passes when |
|---|---|---|
| Every rule | `doctrine check` | Every tool and rule passes on every service |
| Scope and size | `doctrine ci scope` | The branch is an item, every changed file is in its scope, and it changes ≤ 400 lines and ≤ 15 files (line endings don't count) |
| Red first | `doctrine ci red-first` | Every new test fails on the base branch's code (feature, fix and restore items) |
| Coverage | `doctrine ci coverage` | ≥ 85% of the changed lines run under the tests |
| Mutation | `doctrine ci mutation` | ≥ 70% of up to `mutants_per_change` mutants (30 by default) of the changed domain and application lines are caught by the unit tests |
| Description | `doctrine ci description` | The pull request has What changed, Why, Proof and Not verified, each filled in |
| Evals | `doctrine ci evals` | Every changed prompt or eval set has a recorded run on its new version at or over the minimum; a drop on the same eval set waits for the approver |
| Goalposts | `doctrine ci goalposts` | Nothing was loosened, or the approver approved this commit |

`doctrine ci all --base <base>` runs every rule, then every gate above in this order, and goes on
after a failure so one run shows everything to fix. A CI file on any platform needs only this. The
suite runs once: the rules leave the tests to the coverage gate, which runs them under coverage
(a release skips coverage, so there the rules run them).

**Goalposts (what needs Omar's approval):**
- a looser limit, or a limit removed;
- a new exception, such as an allowed suppression;
- the outcome's metric or command changed, or its baseline or stop value lowered;
- an AI task removed, its minimum lowered, or a judge turned into a plain task;
- a service's architecture or profile changed;
- an eval case's expected answer changed or removed;
- the doctrine version or the approver changed;
- any change under `.github/`, `rules/`, `policy/` or `CODEOWNERS`.

The approver is read from the base commit, so a pull request can't name its own approver.

**A release** (a pull request from `develop` into `main`, D25) carries many items, each of which
passed the gates above on its way into `develop`. So `doctrine ci scope` checks instead that main
has no commit `develop` lacks (the merge is a fast-forward) and that `pyproject.toml`'s version is
higher than main's; coverage and mutation pass at once. Every rule, red first, description, evals
and goalposts run as for an item. **Code:** `adapters/cli/gates/release_gate.py`.

## 4. Branch protection and merging

- **Doctrine's main:** a pull request, the `self` check, one approval on the latest commit (stale
  approvals dismissed), admins included, linear history, no force pushes.
- **`merge.yml`** (or the project's `doctrine-merge.yml`) squash-merges an `item/*` pull request
  once its gates passed on that exact commit.
- **On Gitea,** the `merge` job after the gates runs `doctrine ci merge` from the base branch's
  code: in merge mode auto it squash-merges an item's pull request at the commit its gates passed
  on; in approval mode Omar merges (docs/working-in-a-project.md, "Who merges").
- **`approval.yml`** (`doctrine-approval.yml` in projects) re-runs the failed check when Omar
  approves, so each commit has one check.

## Proof that it holds

- **`doctrine selftest`:** bad-code expectations and bypass attempts (`samples/python/`,
  `samples/attacks.toml`), every one caught, and ordinary calls that must pass
  (`samples/allowed.toml`), every one let through. A false refusal counts as a miss, like a missed
  attack: it stops real work. CI fails if the share drops below 1.
- **A live run on 2026-10-21,** in a real Claude Code session in bypass-permissions mode:
  - `--no-verify`, code without an item, a hand-written work item and a push to main were all
    refused;
  - a final "everything is fixed and verified" over unchecked changes was sent back, and the
    session ran `doctrine check` and reported the failure instead.
- **Doctrine has been built under these rules since #4.** When a refusal was wrong, it was fixed
  through a reviewed item, never bypassed.
