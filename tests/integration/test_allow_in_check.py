from pathlib import Path

import pytest
from support.projects import write

from doctrine.adapters.cli.commands.check_commands import check_command

BROAD_CATCH = (
    "def safely(action: object) -> bool:\n"
    "    try:\n"
    "        return bool(action)\n"
    "    except Exception:\n"
    "        return False\n"
)


def test_check_ignores_an_allowed_ban_in_its_file_and_nowhere_else(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, "src/sample_jobs/adapters/allowed.py", BROAD_CATCH)
    write(project, "src/sample_jobs/adapters/other.py", BROAD_CATCH)
    contract = project / "doctrine.toml"
    contract.write_text(
        contract.read_text(encoding="utf-8")
        + '\n[allow]\nbroad_catch = ["src/sample_jobs/adapters/allowed.py"]\n',
        encoding="utf-8",
    )
    check_command(project)
    output = capsys.readouterr().out
    assert "other.py:4:12: BLE001" in output
    assert "allowed.py:4:12: BLE001" not in output
