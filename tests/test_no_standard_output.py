"""With no standard output at all (descriptor 1 closed at start, `workflow
<command> >&-`, so `sys.stdout` is None), every `workflow` command ends
without a traceback and with its usual exit code (#1066, split out of #328's
#1048): what it would have printed goes nowhere.

One test per kind of write a command makes: `print` (`version`),
`sys.stdout.write` (`review-record`, `render`, `hand-off`) and
`sys.stdout.buffer.write` (`pr-template`), each through `cli.main` with
`sys.stdout` None and as a subprocess with descriptor 1 really closed
(`stdout=subprocess.DEVNULL` is a standard output; closing it isn't). Then
every command, through `cli.main`, against the same command with a standard
output.
"""

import io
import json
import os
import re
import subprocess
import sys

import pytest

from changelog_notes import entry, released
from conftest import KIT
from test_briefing_review import SLOTS, TEMPLATE, _charter, _project
from workflow import cli

CLI = KIT / "scripts/workflow.py"
HEAD = "3f2a9c0b7de14a2c9e8f5d6b1a0c3e2f4d5b6a7c"


def _env(monkeypatch, root):
    monkeypatch.chdir(root)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    for k in ("WORKFLOW_EXPERIENCE", "CLAUDE_CONFIG_DIR", "WORKFLOW_ROLE"):
        monkeypatch.delenv(k, raising=False)


def _subenv(root) -> dict:
    full = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8", "WORKFLOW_ROLE")}
    return {**full, "CLAUDE_PROJECT_DIR": str(root), "WORKFLOW_UPDATE_CHECK": "off"}


def _closed(root, *args) -> subprocess.CompletedProcess:
    """The command run with descriptor 1 closed before it starts, as `workflow <command> >&-` runs it."""
    return subprocess.run([sys.executable, str(CLI), *args], cwd=root, env=_subenv(root), stdin=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, preexec_fn=lambda: os.close(1), timeout=120)


def _spec(root) -> str:
    (root / "spec.md").write_text("## Problem Statement\n\nThe notes list shows the oldest note first.\n", encoding="utf-8")
    return str(root / "spec.md")


def _render_args(root) -> list[str]:
    _project(root)
    (root / "charter.json").write_text(json.dumps(_charter()), encoding="utf-8")
    return ["render", "--template", str(TEMPLATE), "--ticket", "ticket.json", "--charter", "charter.json",
            "--slots", "slots.json", "--tracking", "11"]


# What each kind of write is tried with.
WRITES = {
    "print": lambda root: ["version", "--repo"],
    "review-record": lambda root: ["review-record", "--kind", "spec", "--round", "1", "--body", _spec(root),
                                   "--reviewers", "spec,correctness", "--clean"],
    "render": _render_args,
    "hand-off": lambda root: ["hand-off", "--commit", HEAD, "--round", "0", "--passes", "0"],
    "pr-template": lambda root: ["pr-template"],
}


def _with_output(monkeypatch, capsys, argv) -> tuple[int, str]:
    """The command's exit code and output with a standard output, to check the args do write something."""
    code = cli.main(argv)
    return code, capsys.readouterr().out


@pytest.mark.parametrize("kind", WRITES)
def test_no_standard_output_through_main(kind, monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    argv = WRITES[kind](tmp_path)
    code, out = _with_output(monkeypatch, capsys, argv)
    assert code == 0 and out, (code, capsys.readouterr().err)
    monkeypatch.setattr(sys, "stdout", None)
    assert cli.main(argv) == code
    assert sys.stdout is None  # left as it was found
    assert capsys.readouterr().err == ""


@pytest.mark.parametrize("kind", WRITES)
def test_no_standard_output_as_a_subprocess(kind, tmp_path):
    p = _closed(tmp_path, *WRITES[kind](tmp_path))
    assert p.stderr.decode() == ""
    assert p.returncode == 0


def test_render_still_writes_its_file_with_no_standard_output(tmp_path):
    """`render --out F --print` writes the file and prints nowhere."""
    p = _closed(tmp_path, *_render_args(tmp_path), "--out", "briefing.md", "--print")
    assert (p.returncode, p.stderr.decode()) == (0, "")
    assert (tmp_path / "briefing.md").read_text(encoding="utf-8").rstrip().splitlines()[-1].startswith("Briefing ")


def test_a_refusal_still_reaches_standard_error(monkeypatch, capsys, tmp_path):
    """Only standard output is missing: a command's refusal is its usual line and exit code."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", None)
    assert cli.main(["hand-off", "--commit", "nope", "--round", "0", "--passes", "0"]) == 2
    assert capsys.readouterr().err.startswith("workflow hand-off: ")


def test_a_hook_with_no_standard_output(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    monkeypatch.setenv("WORKFLOW_ROLE", "ticket")
    (tmp_path / ".claude/workflow").mkdir(parents=True)
    (tmp_path / ".claude/workflow/profile.toml").write_text('[project]\nname = "demo"\nrepo = "acme/demo"\n', encoding="utf-8")
    event = {"tool_name": "Bash", "tool_input": {"command": "git push --force origin main"}}
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(event).encode()), encoding="utf-8"))
    monkeypatch.setattr(sys, "stdout", None)
    assert cli.main(["hook", "guard"]) == 0
    assert capsys.readouterr().err == ""


# Every command.


def _commands(capsys) -> list[str]:
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    usage = capsys.readouterr().out
    names = re.search(r"\{([a-z0-9,-]+)\}", usage)
    assert names, usage
    return names.group(1).split(",")


def _ends(argv) -> int:
    """The exit code, `main`'s or argparse's; any other exception fails the test."""
    try:
        return cli.main(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1


def test_every_command_ends_with_its_usual_exit_code(monkeypatch, capsys, tmp_path):
    """Each command as it is given no arguments (most refuse, some run): the same exit code with no
    standard output as with one, and no traceback."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))  # no `gh` or `git` to reach the network
    names = _commands(capsys)
    assert {"version", "pr-template", "review-record", "render", "hand-off", "doctor", "hook"} <= set(names)
    for name in names:
        argv = [name, "guard"] if name == "hook" else [name]
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"{}"), encoding="utf-8"))
        usual = _ends(argv)
        capsys.readouterr()
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"{}"), encoding="utf-8"))
        monkeypatch.setattr(sys, "stdout", None)
        assert _ends(argv) == usual, name
        assert sys.stdout is None, name
        monkeypatch.undo()
        _env(monkeypatch, tmp_path)
        monkeypatch.setenv("PATH", str(tmp_path))
        assert "Traceback" not in capsys.readouterr().err, name


# The record of it.


def test_the_architecture_page_says_what_a_command_does_with_no_standard_output():
    lines = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    stdout = next(l for l in lines if l.startswith("- `_Stdout`: in `cli.py`"))
    assert "no standard output" in stdout
    assert "#1066" in stdout


def test_the_changelog_notes_it_and_version_is_not_bumped():
    note = entry("#1066")
    assert "no standard output" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_no_standard_output.py" in note
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelog_note_quotes_no_error_pr_template_did_not_give():
    """Before #1066, `pr-template` ended on `'flush'`, the other three on `'write'`: the note never
    says all four ended on `'write'`."""
    note = entry("#1066")
    assert "no attribute 'write'" not in note or "'flush'" in note
