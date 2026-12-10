"""Omar's decision 3 (2026-12-10): a session never merges on Gitea either. A merge happens through
the pipeline or by Omar, like `gh pr merge` on GitHub."""

import pytest

from doctrine.domain.safety.command_policy import CommandContext, judge_command

ON_ITEM = CommandContext(current_branch="item/8-gitea", in_project=True)
API = "https://gitea.omar-hq.com/api/v1"


@pytest.mark.parametrize(
    "command",
    [
        "tea pulls merge --style rebase 3",
        "C:\\Gitea\\bin\\tea.exe pulls merge --login omar-hq --repo OmarAbdo/Hunter 12",
        "tea pr merge 3",
        f"curl -X POST {API}/repos/OmarAbdo/Hunter/pulls/3/merge",
        "tea api -X POST repos/OmarAbdo/Hunter/pulls/3/merge",
        "tea api -X DELETE repos/OmarAbdo/doctrine/branch_protections/develop",
        "tea api -X PUT repos/OmarAbdo/doctrine/collaborators/claude",
    ],
)
def test_a_merge_or_a_setting_on_gitea_is_refused(command: str) -> None:
    assert not judge_command(command, ON_ITEM).allowed


@pytest.mark.parametrize(
    "command",
    [
        "tea pulls create --head item/8-gitea --base develop --title x",
        "tea api repos/OmarAbdo/doctrine/pulls?state=open",
        "tea api -X PATCH -d @body.json repos/OmarAbdo/doctrine/pulls/31",
        "tea comment 6 'Out of this epic'",
    ],
)
def test_opening_reading_and_describing_pull_requests_runs(command: str) -> None:
    assert judge_command(command, ON_ITEM).allowed
