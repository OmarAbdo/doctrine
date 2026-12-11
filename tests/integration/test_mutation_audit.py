"""Epic fast, scoped, guaranteed CI, item 5.2: the mutation gate only ever saw the lines a pull
request changed, and on Hunter it never ran. `doctrine audit mutation` runs every mutant of the
code as it is now, module by module, with the unit tests that import each module, and keeps its
results so a long run resumes where it stopped."""

from pathlib import Path

import pytest
from support.projects import commit_all, write

from doctrine.adapters.cli.main import main
from doctrine.adapters.storage import audit_results
from doctrine.application.mutation import MutationReport

ADULT = "def adult(age: int) -> bool:\n    return age >= 18\n"
SHARP = (
    "from sample_jobs.domain.age import adult\n\n\n"
    "def test_eighteen_is_adult() -> None:\n    assert adult(18) is True\n\n\n"
    "def test_seventeen_is_not() -> None:\n    assert adult(17) is False\n"
)
DOUBLE = "def double(number: int) -> int:\n    return number * 2\n"
BLUNT = (
    "from sample_jobs.domain.doubling import double\n\n\ndef test_runs() -> None:\n    double(3)\n"
)


@pytest.fixture
def audited(project: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    write(project, "src/sample_jobs/domain/age.py", ADULT)
    write(project, "tests/unit/test_age.py", SHARP)
    write(project, "src/sample_jobs/domain/doubling.py", DOUBLE)
    write(project, "tests/unit/test_doubling.py", BLUNT)
    commit_all(project, "Two modules, one tested well")
    monkeypatch.chdir(project)
    return project


def test_the_audit_names_the_survivors_of_each_module(
    audited: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["audit", "mutation"]) == 1
    out = capsys.readouterr().out
    assert "src/sample_jobs/domain/age.py: 3 of 3 killed" in out
    assert "src/sample_jobs/domain/doubling.py: 0 of 3 killed" in out
    assert "survived: src/sample_jobs/domain/doubling.py:2" in out


def test_a_second_run_resumes_instead_of_starting_over(
    audited: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["audit", "mutation"])
    capsys.readouterr()
    main(["audit", "mutation"])
    assert capsys.readouterr().out.count("(audited before)") == 2


def test_a_changed_module_is_audited_again(
    audited: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    main(["audit", "mutation"])
    write(audited, "src/sample_jobs/domain/age.py", ADULT.replace("18", "21"))
    capsys.readouterr()
    main(["audit", "mutation"])
    assert capsys.readouterr().out.count("(audited before)") == 1


def test_results_are_kept_by_module_and_content(project: Path) -> None:
    report = MutationReport(total=3, survivors=("src/a.py:2 2 became 3",))
    audit_results.record_audit(project, "src/a.py", DOUBLE, report)
    results = audit_results.audited(project)
    assert results[("src/a.py", audit_results.fingerprint(DOUBLE))] == report
    assert ("src/a.py", audit_results.fingerprint(ADULT)) not in results
