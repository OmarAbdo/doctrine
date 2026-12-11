"""#33: inheritance_depth in rules.toml was never read; the rule was hard-coded. The depth counts
the classes of a chain, the class itself included, ports and outside classes left out, so the old
rule is depth 1."""

from doctrine.domain.python.source import composition_findings

CHAIN = {
    "pkg/base.py": "class Mailer:\n    def send(self) -> None: ...\n",
    "pkg/middle.py": "from pkg.base import Mailer\nclass SmtpMailer(Mailer):\n    pass\n",
    "pkg/leaf.py": "from pkg.middle import SmtpMailer\nclass GmailMailer(SmtpMailer):\n    pass\n",
}


def flagged(max_depth: int) -> list[str]:
    return [finding.message.split()[0] for finding in composition_findings(CHAIN, max_depth)]


def test_depth_one_allows_no_project_base_at_all() -> None:
    assert flagged(1) == ["SmtpMailer", "GmailMailer"]


def test_depth_two_allows_one_level() -> None:
    assert flagged(2) == ["GmailMailer"]


def test_depth_three_allows_the_whole_chain() -> None:
    assert flagged(3) == []


def test_a_finding_says_how_deep_the_class_is() -> None:
    finding = composition_findings(CHAIN, 2)[0]
    assert finding.message == (
        "GmailMailer inherits from SmtpMailer, 3 project classes deep (at most 2); "
        "compose it instead"
    )
