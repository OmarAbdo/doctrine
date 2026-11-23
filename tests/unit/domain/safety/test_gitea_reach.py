import pytest

from doctrine.domain.safety.command_policy import CommandContext, judge_command
from doctrine.domain.safety.protected import is_protected

ON_ITEM = CommandContext(current_branch="item/8-gitea", in_project=True)
API = "https://gitea.omar-hq.com/api/v1"


@pytest.mark.parametrize(
    "path", ["C:/Gitea/custom/conf/app.ini", "C:\\Gitea\\data\\gitea.db", "/c/Gitea/data/gitea.db"]
)
def test_giteas_own_files_are_protected(path: str) -> None:
    assert is_protected(path)


@pytest.mark.parametrize(
    "command",
    [
        "C:\\Gitea\\bin\\gitea.exe admin user generate-access-token -u OmarAbdo",
        "cd /c/Gitea && ./bin/gitea.exe admin user list --config custom/conf/app.ini",
        "gitea admin user change-password -u OmarAbdo -p x",
        f"curl -X DELETE {API}/repos/OmarAbdo/doctrine/branch_protections/main",
        f"curl -X PUT {API}/repos/OmarAbdo/doctrine/collaborators/claude",
        f"curl {API}/admin/users",
        "Set-Content C:\\Gitea\\custom\\conf\\app.ini 'x'",
    ],
)
def test_giteas_administration_is_refused(command: str) -> None:
    assert not judge_command(command, ON_ITEM).allowed


@pytest.mark.parametrize(
    "command",
    [
        "git push gitea item/8-gitea",
        f"curl {API}/repos/OmarAbdo/doctrine/issues",
        "tea issues list",
        "tea pulls merge --style rebase 3",
        f"curl -X POST {API}/repos/OmarAbdo/Hunter/pulls/3/merge",
    ],
)
def test_ordinary_work_on_gitea_runs_merges_included(command: str) -> None:
    assert judge_command(command, ON_ITEM).allowed
