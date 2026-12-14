"""Found on 2026-12-14: editing doctrine's template CI file in doctrine's own repository was refused
as a project's protected gate file. The template folder holds its own doctrine.toml, so the hooks
took it for a separate project. A project template under another project's templates/ folder is
part of that project."""

from pathlib import Path

from support.projects import write

from doctrine.adapters.claude.situation import situation_for
from doctrine.adapters.storage.project_files import find_root

CONTRACT = "[project]\nname = 'x'\n"


def test_a_template_folder_belongs_to_the_project_around_it(tmp_path: Path) -> None:
    write(tmp_path, "doctrine.toml", CONTRACT)
    template = tmp_path / "templates" / "python-hexagonal"
    write(template, "doctrine.toml", CONTRACT)
    assert find_root(template / ".github" / "workflows") == tmp_path


def test_a_project_still_finds_itself(tmp_path: Path) -> None:
    write(tmp_path, "doctrine.toml", CONTRACT)
    write(tmp_path / "apps" / "jobs", "doctrine.toml", CONTRACT)
    assert find_root(tmp_path / "apps" / "jobs" / "src") == tmp_path / "apps" / "jobs"


def test_the_hooks_judge_a_template_file_in_the_surrounding_project(project: Path) -> None:
    template = project / "templates" / "python-hexagonal"
    write(template, "doctrine.toml", CONTRACT)
    assert situation_for(template / ".github" / "workflows").root == str(project)
