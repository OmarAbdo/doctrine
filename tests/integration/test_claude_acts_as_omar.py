"""Claude's GitHub work is Omar's own (D25): the admin settings name no bot and hold no token.

GitHub suspended both bot accounts. Every update copied the first one's token forward, so each
`gh` call and each push to github.com from a session failed with "account suspended".
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")
POLICY = Path(__file__).resolve().parents[2] / "policy"

pytestmark = pytest.mark.skipif(POWERSHELL is None, reason="PowerShell isn't installed")

POLICY_FILES = (
    "managed-settings.template.json",
    "update.ps1",
    "doctrine-release.psm1",
    "CLAUDE.md",
)


def release(home: Path) -> Path:
    folder = home / "releases" / "abc"
    (folder / "source" / "policy").mkdir(parents=True)
    for name in POLICY_FILES:
        shutil.copy(POLICY / name, folder / "source" / "policy" / name)
    return folder


def test_an_update_drops_the_bot_token_and_name_the_last_install_stored(tmp_path: Path) -> None:
    home, claude = tmp_path / "Doctrine", tmp_path / "ClaudeCode"
    claude.mkdir()
    settings = claude / "managed-settings.json"
    bot = {"GH_TOKEN": "ghp_of_a_suspended_bot", "GIT_AUTHOR_NAME": "OmarAbdosBot"}
    settings.write_text(json.dumps({"env": bot}), encoding="utf-8")
    script = (
        f"$ErrorActionPreference = 'Stop'; Import-Module '{POLICY / 'doctrine-release.psm1'}'; "
        f"Set-CurrentRelease -Release '{release(home)}' -Commit abc -Python 'C:/Python/python.exe' "
        f"-HomeDir '{home}' -ClaudeDir '{claude}'"
    )
    finished = subprocess.run(
        [str(POWERSHELL), "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert finished.returncode == 0, finished.stderr
    assert json.loads(settings.read_text(encoding="utf-8-sig"))["env"] == {}
