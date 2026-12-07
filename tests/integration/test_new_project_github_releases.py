"""A new project's GitHub repository only receives releases, pushed as Omar (D25).

The script still made GitHub the place of pull requests: approval and gates required on main, a
bot added as a writer. On GitHub there are no pull requests any more, so a release push from
Omar must get through, and nothing may rewrite main.
"""

from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "policy" / "new-project-github.ps1"


def test_main_on_github_only_refuses_force_pushes_and_deletion() -> None:
    """GitHub's protection call needs every key; the pull request rules are there, as null."""
    text = SCRIPT.read_text(encoding="utf-8")
    for rule in (
        '"allow_force_pushes": false',
        '"allow_deletions": false',
        '"required_pull_request_reviews": null',
        '"required_status_checks": null',
    ):
        assert rule in text, rule
    for pull_request_rule in ("required_approving_review_count", "gates / gates"):
        assert pull_request_rule not in text, pull_request_rule


def test_no_bot_is_added_and_no_token_is_borrowed() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    for bot_step in ("collaborators", "repository_invitations", "GH_TOKEN", "$Bot"):
        assert bot_step not in text, bot_step


def test_github_is_the_github_remote_and_runs_no_workflows() -> None:
    """Gitea is `origin` in every project. The doctrine workflows run on Gitea's runner; on
    GitHub they would only fail and add traffic."""
    text = SCRIPT.read_text(encoding="utf-8")
    assert '"--remote", "github"' in text
    assert "actions/permissions" in text
