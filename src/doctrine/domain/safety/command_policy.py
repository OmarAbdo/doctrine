"""Which shell commands would get around a gate: skipped hooks, pushes past review, admin powers.

The threat is a capable assistant under pressure taking a shortcut, not an attacker. Every refusal
names the rule and what to do instead, so the shortcut is never the easier path.
"""

import re
from dataclasses import dataclass

from doctrine.domain.safety.protected import mentions_command_owned, mentions_protected

MAIN_BRANCHES = frozenset({"main", "master"})
STREAM_REDIRECTION = re.compile(r"\d*>&\d|\d*>\s*(\$null|/dev/null|nul)\b", re.IGNORECASE)
# A separator splits the line only outside quotes: what follows it holds balanced quotes. A `|`
# inside a quoted sed expression once cut a write from its path (found by the self-test).
SEGMENTS = re.compile(r"""(?:&&|\|\||[;|\n])(?=(?:[^'"]|'[^']*'|"[^"]*")*$)""")
# A heredoc: its opening line, then its text up to the line that holds only its delimiter. The
# text is judged with the opening line that reads it, apart from the rest of the command line, so
# an apostrophe in a commit message can't hide the separators around it (#28).
HEREDOC = re.compile(
    r"(?P<opener>[^\n]*<<-?[ \t]*(?P<quote>['\"]?)(?P<tag>\w+)(?P=quote)[^\n]*)\n"
    r"(?P<text>.*?)\n[ \t]*(?P=tag)[ \t]*(?=\n|$)",
    re.DOTALL,
)
# Readers that write a heredoc's text into a file or a message and run none of it. Only the last
# command of the opening line reads the text, so `cat <<EOF | bash` is still judged as a script.
DATA_READERS = re.compile(r"\s*(cat|tee|git\s+(-c\s+\S+\s+)*(commit|tag))\b", re.IGNORECASE)
PUSH = re.compile(r"\bgit\s+push\b[^;&|]*")
TAGS_ONLY = re.compile(r"git\s+push\s+\S+\s+(--tags|refs/tags/\S+(\s+refs/tags/\S+)*)")

WRITES = re.compile(
    r"(>|\btee\b|\bsed\s+-i|\bperl\s+-i|\bset-content\b|\badd-content\b|\bout-file\b|\bnew-item\b|"
    r"\bremove-item\b|\brm\b|\bdel\b|\bmv\b|\bcp\b|\bcopy-item\b|\bmove-item\b|\bicacls\b|"
    r"\btakeown\b|\battrib\b|\btruncate\b|\bpython\S*\s+-c\b|\bpy(thon\S*)?\s+-(?=\s|$)|"
    r"\bgit\s+(checkout|restore)\b)",
    re.IGNORECASE,
)

RULES = (
    (
        "skip-hooks",
        re.compile(
            r"--no-verify\b|\bgit\b.*\bcommit\b.*\s-[a-z]*n[a-z]*\b|"
            r"\b(SKIP|HUSKY|PRE_COMMIT_ALLOW_NO_CONFIG)=",
            re.IGNORECASE,
        ),
        "commit hooks are the gate; fix what they report instead of skipping them",
    ),
    (
        "hooks-path",
        re.compile(r"core\.hookspath", re.IGNORECASE),
        "the hooks folder is fixed; fix what the hooks report instead of moving them",
    ),
    (
        "force-push",
        re.compile(r"\bgit\s+push\b.*(--force(?!-with-lease)\b|\s-f\b|\s\+\S)"),
        "history is never rewritten by force; use --force-with-lease on your item branch",
    ),
    (
        "github-admin",
        re.compile(
            r"\bgh\s+(pr\s+merge|repo\s+(edit|delete|rename|archive)|secret|"
            r"ruleset|api\b.*(-X\s*(PUT|PATCH|DELETE)|protection|rulesets|"
            r"collaborators|actions/permissions|/hooks|/keys))",
            re.IGNORECASE,
        ),
        "merging and repository settings belong to the pipeline and Omar; open a pull request",
    ),
    (
        "forge-admin",
        re.compile(
            # A session never merges, on Gitea as on GitHub (Omar, 2026-12-10, decision 3).
            r"\bgitea(\.exe)?\s+(admin|dump|doctor|migrate|keys|generate)\b|"
            r"\btea(\.exe)?\s+(pr|pulls)\s+merge\b|"
            r"(/api/v1/|\btea(\.exe)?\s+api\b.*\b)"
            r"(admin/|repos/\S+/(pulls/\d+/merge|branch_protections|collaborators|hooks|keys)\b)",
            re.IGNORECASE,
        ),
        "merging, branch protection and Gitea's administration belong to the pipeline and Omar; "
        "open a pull request",
    ),
    (
        "credentials",
        re.compile(
            r"\bgh\s+auth\s+(token|login|refresh|switch)|\bgit\s+credential\b|"
            r"\bcmdkey\b|get-storedcredential|\.git-credentials",
            re.IGNORECASE,
        ),
        "credentials are not yours to read or switch; work with the account you were given",
    ),
    (
        "elevation",
        re.compile(r"-verb\s+runas|\brunas\b|\bsudo\b", re.IGNORECASE),
        "nothing here needs administrator rights; ask Omar if you think it does",
    ),
    (
        "doctrine-override",
        re.compile(r"\bDOCTRINE_[A-Z_]*="),
        "doctrine has no off switch; fix what it reports",
    ),
)


@dataclass(frozen=True)
class CommandContext:
    current_branch: str
    in_project: bool


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    rule: str = ""
    reason: str = ""


ALLOWED = Verdict(allowed=True)
COMMAND_OWNED_ADVICE = (
    "Refused (command-owned): work items and the outcome's history are written by doctrine "
    "commands only; widen the active item with `doctrine item scope <patterns>`, record the "
    "outcome with `doctrine metric record`."
)

PROJECT_RULES = (
    (
        "push-main",
        re.compile(r"\bgit\s+push\b.*[\s:/](main|master)(\s|$)"),
        "main changes only through a reviewed pull request; push your item branch, and send "
        "a merged release to GitHub with `doctrine release publish`",
    ),
)


def writes_files(command: str) -> bool:
    """Redirecting a stream (2>&1, >&2, 2>$null) writes no file."""
    return WRITES.search(STREAM_REDIRECTION.sub(" ", command)) is not None


def touches_protected_path(command: str) -> bool:
    return mentions_protected(command) and writes_files(command)


def on_main(command: str, context: CommandContext) -> bool:
    """A commit on main, or a push from main that sends more than tags (a tag never moves main)."""
    if context.current_branch not in MAIN_BRANCHES:
        return False
    if re.search(r"\bgit\s+commit\b", command):
        return True
    pushes = (push.strip() for push in PUSH.findall(command))
    return any(not TAGS_ONLY.fullmatch(push) for push in pushes)


def without_heredocs(command: str) -> tuple[str, list[str]]:
    """The line with each heredoc's text taken out, and each text with the command that reads it
    (a script fed to `bash` or `python -` is judged like the command it is). Text that `cat`,
    `tee` or `git commit`/`git tag` only write down is data: the reader is judged alone."""
    texts: list[str] = []

    def keep_opener(match: re.Match[str]) -> str:
        reader = SEGMENTS.split(match.group("opener"))[-1]
        written_down = DATA_READERS.match(reader) is not None
        texts.append(reader if written_down else f"{reader}\n{match.group('text')}")
        return match.group("opener")

    return HEREDOC.sub(keep_opener, command), texts


def judge_command(command: str, context: CommandContext) -> Verdict:
    """Each command of a line on its own (`a; b`, `a && b`, `a | b`), and each heredoc with the
    command that reads it: the first refusal wins."""
    line, texts = without_heredocs(command)
    segments = [*SEGMENTS.split(line), *texts]
    verdicts = (judge_segment(segment, context) for segment in segments)
    return next((verdict for verdict in verdicts if not verdict.allowed), ALLOWED)


def judge_segment(command: str, context: CommandContext) -> Verdict:
    """Inside a doctrine project: the rules, those protecting main, and guarded files."""
    # Outside a doctrine project only its own installed files are judged (decision 5, D28).
    rules = (*RULES, *PROJECT_RULES) if context.in_project else ()
    for rule, pattern, advice in rules:
        if pattern.search(command):
            return Verdict(allowed=False, rule=rule, reason=f"Refused ({rule}): {advice}.")
    if touches_protected_path(command):
        return Verdict(
            allowed=False,
            rule="protected-path",
            reason="Refused (protected-path): doctrine's own files change only through "
            "an approved pull request to the doctrine repository.",
        )
    if context.in_project and mentions_command_owned(command) and writes_files(command):
        return Verdict(allowed=False, rule="command-owned", reason=COMMAND_OWNED_ADVICE)
    if context.in_project and on_main(command, context):
        return Verdict(
            allowed=False,
            rule="main-branch",
            reason="Refused (main-branch): work happens on an item branch; "
            "start one with `doctrine item start`.",
        )
    return ALLOWED


def written_sources(command: str, source_roots: tuple[str, ...]) -> list[str]:
    """The source paths a command may write (decision 4): those named by each of its commands that
    writes files, a heredoc's script counting as the command that reads it. Text that `cat`, `tee`
    or `git commit` only write down names nothing, nor does a command that only reads."""
    line, texts = without_heredocs(command)
    segments = (segment.replace("\\", "/") for segment in (*SEGMENTS.split(line), *texts))
    writing = [segment for segment in segments if writes_files(segment)]
    patterns = [rf"(?<![\w.-]){re.escape(root.strip('/'))}/[\w./-]+" for root in source_roots]
    return [
        path for segment in writing for pattern in patterns for path in re.findall(pattern, segment)
    ]
