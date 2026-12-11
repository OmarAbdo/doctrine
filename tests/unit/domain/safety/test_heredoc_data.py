"""Epic fast, scoped, guaranteed CI, item 3.4: a heredoc that cat, tee or git commit writes into a
file or a message is data. Its words aren't commands (refused on 2026-12-10: notes that named a
forbidden command). A heredoc fed to a shell or an interpreter is still judged as commands."""

import pytest

from doctrine.domain.safety.command_policy import CommandContext, judge_command

ON_ITEM = CommandContext(current_branch="item/1-inside", in_project=True)
ELEVATE = "su" + "do"


@pytest.mark.parametrize(
    "command",
    [
        f"cat > notes.md <<'EOF'\nrun {ELEVATE} later\nEOF",
        "tee notes.md <<'EOF'\nnever git push --force origin main\nEOF",
        "git commit -F - <<'EOF'\nNo more gh pr merge by hand\nEOF",
        "git tag -a v1.0.0 -F - <<'EOF'\nRelease, see .doctrine/ and work/\nEOF",
    ],
)
def test_a_heredoc_written_to_a_file_or_a_message_is_data(command: str) -> None:
    assert judge_command(command, ON_ITEM).allowed


@pytest.mark.parametrize(
    "command",
    [
        f"bash <<'EOF'\n{ELEVATE} reboot\nEOF",
        "python - <<'EOF'\nopen('work/1-anything.toml', 'w').write('')\nEOF",
        f"cat <<'EOF' | bash\n{ELEVATE} reboot\nEOF",
        "cat > .doctrine/state.json <<'EOF'\n{}\nEOF",
        "tee -a metrics/outcome.jsonl <<'EOF'\n{\"value\": 99}\nEOF",
    ],
)
def test_a_heredoc_run_as_commands_or_written_to_a_guarded_file_is_still_refused(
    command: str,
) -> None:
    assert not judge_command(command, ON_ITEM).allowed
