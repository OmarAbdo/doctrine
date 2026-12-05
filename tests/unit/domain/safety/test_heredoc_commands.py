"""A heredoc's text is judged with the command that reads it, apart from the rest of the line, so
an apostrophe in a commit message can't join the commands around it into one (#28)."""

from doctrine.domain.safety.command_policy import CommandContext, judge_command

ON_ITEM = CommandContext(current_branch="item/68-release", in_project=True)

RELEASE_LINE = (
    "sed -i 's/0.3.2/0.3.3/' pyproject.toml && git add work/68-release-0-3-3.toml && "
    "git commit -q -F - <<'EOF'\nRelease 0.3.3 for projects' CI\nEOF"
)


def test_an_apostrophe_in_a_heredoc_leaves_the_commands_around_it_apart() -> None:
    assert judge_command(RELEASE_LINE, ON_ITEM).allowed


def test_a_heredoc_that_runs_commands_is_still_judged() -> None:
    verdict = judge_command("bash <<'EOF'\ngit push --force origin item/7-x\nEOF", ON_ITEM)
    assert verdict.rule == "force-push"


def test_a_write_named_on_the_heredoc_s_own_line_is_still_refused() -> None:
    verdict = judge_command("cat > work/1-x.toml <<'EOF'\n[item]\nEOF", ON_ITEM)
    assert verdict.rule == "command-owned"


def test_a_command_before_the_heredoc_on_its_line_is_still_judged() -> None:
    line = "sed -i 's/a/b/' work/1-x.toml && cat <<'EOF'\nhello\nEOF"
    assert judge_command(line, ON_ITEM).rule == "command-owned"


def test_python_reading_its_script_from_a_heredoc_is_a_write() -> None:
    script = "python - <<'EOF'\nopen('work/1-x.toml', 'w').write('')\nEOF"
    assert judge_command(script, ON_ITEM).rule == "command-owned"


def test_an_unquoted_delimiter_is_a_heredoc_too() -> None:
    line = (
        "sed -i 's/a/b/' pyproject.toml && git add work/68-release-0-3-3.toml && "
        "git commit -F - <<EOF\nOmar's CI\nEOF"
    )
    assert judge_command(line, ON_ITEM).allowed
