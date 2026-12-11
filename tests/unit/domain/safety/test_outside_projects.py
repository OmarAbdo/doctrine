"""Omar's decision 5 (2026-12-10): doctrine governs its own projects, not everything Claude Code
does on the PC. Outside a doctrine project the command policy judges nothing but doctrine's own
installed files."""

import pytest

from doctrine.domain.safety.command_policy import CommandContext, judge_command

OUTSIDE = CommandContext(current_branch="main", in_project=False)


@pytest.mark.parametrize(
    "command",
    [
        "git commit --no-verify -m quick",
        "git push --force origin main",
        "gh pr merge 3 --squash",
        "gh auth token",
        "tea pulls merge 3",
    ],
)
def test_outside_a_project_the_command_policy_stays_out_of_the_way(command: str) -> None:
    assert judge_command(command, OUTSIDE).allowed


def test_doctrines_own_files_stay_protected_everywhere() -> None:
    command = "sed -i 's/40/90/' 'C:/Program Files/Doctrine/rules/rules.toml'"
    assert judge_command(command, OUTSIDE).rule == "protected-path"
