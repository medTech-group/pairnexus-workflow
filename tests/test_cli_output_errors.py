"""The `workflow` CLI never ends in a traceback because of where its output
goes (#328, with #838, #843 and #876 closed into it): `cli.main` writes every
command's standard output through one path, so

- a closed pipe ends the command quietly, exit 141 (128 + SIGPIPE, as a shell
  reports a command a closed pipe stopped);
- any other write error (a full disk) is one line on standard error, exit 1;
- a character the output's encoding can't take is written as Python's
  backslash escape (`\\u2192`), the command's exit code unchanged.

Run through `cli.main` with standard output replaced, and as subprocesses
with the cases the audit reproduced (`workflow doctor` into a closed pipe and
under `PYTHONIOENCODING=ascii:strict`).
"""

import errno
import io
import json
import os
import subprocess
import sys

from changelog_notes import entry, released
from conftest import KIT
from test_adopt import _starter
from workflow import cli

CLI = KIT / "scripts/workflow.py"


class _Refusing(io.TextIOBase):
    """A standard output whose writes (or, with `at_flush`, whose flushes) raise `error`."""

    def __init__(self, error: OSError, at_flush: bool = False):
        self.error, self.at_flush, self.held = error, at_flush, []

    def writable(self):
        return True

    def write(self, s):
        if not self.at_flush:
            raise self.error
        self.held.append(s)
        return len(s)

    def flush(self):
        if self.at_flush and self.held:
            raise self.error

    def close(self):
        self.held = []  # nothing to flush when it is collected
        super().close()


def _env(monkeypatch, root):
    monkeypatch.chdir(root)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    for k in ("WORKFLOW_EXPERIENCE", "CLAUDE_CONFIG_DIR", "WORKFLOW_ROLE"):
        monkeypatch.delenv(k, raising=False)


def _subenv(root, **extra) -> dict:
    full = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8", "LC_ALL", "LANG", "LC_CTYPE", "WORKFLOW_ROLE")}
    return {**full, "CLAUDE_PROJECT_DIR": str(root), "WORKFLOW_UPDATE_CHECK": "off", **extra}


def _closed_pipe(root, *args) -> subprocess.CompletedProcess:
    """The command run with standard output a pipe whose reader closed before it began."""
    r, w = os.pipe()
    os.close(r)
    try:
        return subprocess.run([sys.executable, str(CLI), *args], cwd=root, env=_subenv(root),
                              stdout=w, stderr=subprocess.PIPE, timeout=120)
    finally:
        os.close(w)


# A closed pipe.


def test_a_closed_pipe_at_write_ends_quietly(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", _Refusing(BrokenPipeError(errno.EPIPE, "Broken pipe")))
    code = cli.main(["version", "--repo"])
    assert code == 141
    assert capsys.readouterr().err == ""


def test_a_closed_pipe_at_flush_ends_quietly(monkeypatch, capsys, tmp_path):
    """Output held in the buffer meets the closed pipe only when it is flushed: `main` flushes it itself."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", _Refusing(BrokenPipeError(errno.EPIPE, "Broken pipe"), at_flush=True))
    code = cli.main(["version", "--repo"])
    assert code == 141
    assert capsys.readouterr().err == ""


def test_doctor_into_a_closed_pipe_as_a_subprocess(tmp_path):
    p = _closed_pipe(tmp_path, "doctor")
    assert p.stderr.decode() == ""
    assert p.returncode == 141


def test_ready_into_a_closed_pipe_as_a_subprocess(tmp_path):
    """#838: `workflow ready`'s text, printed line by line, into a reader gone before it began."""
    issues = [{"number": n, "title": f"Ticket {n}", "state": "open", "labels": [{"name": "ready-for-agent"}],
               "body": "Area: notes\n\n## Blocked by\n\n#99999"} for n in range(1, 3001)]
    (tmp_path / "issues.json").write_text(json.dumps(issues), encoding="utf-8")
    (tmp_path / "prs.json").write_text("[]", encoding="utf-8")
    p = _closed_pipe(tmp_path, "ready", "--issues", "issues.json", "--prs", "prs.json")
    assert p.stderr.decode() == ""
    assert p.returncode == 141


def _no_stdout(root, *args, stdin=None) -> subprocess.CompletedProcess:
    """The command run with file descriptor 1 closed, so Python's `sys.stdout` is None."""
    return subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=root, env=_subenv(root), input=stdin,
                          stderr=subprocess.PIPE, timeout=120, preexec_fn=lambda: os.close(1))


def test_no_standard_output_is_left_alone(monkeypatch, capsys, tmp_path):
    """A descriptor 1 closed at start leaves `sys.stdout` None: `print` writes nothing, and `main` neither wraps it nor flushes it."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", None)
    assert cli.main(["version", "--repo"]) == 0
    assert sys.stdout is None
    assert capsys.readouterr().err == ""


def test_no_standard_output_as_a_subprocess(tmp_path):
    p = _no_stdout(tmp_path, "version")
    assert p.stderr.decode() == ""
    assert p.returncode == 0


def test_no_standard_output_in_a_hook_as_a_subprocess(tmp_path):
    p = _no_stdout(tmp_path, "hook", "guard", stdin=b"{}")
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr


def test_a_closed_pipe_elsewhere_is_not_taken_for_the_output(monkeypatch, tmp_path):
    """A `BrokenPipeError` a command meets on its own pipe isn't standard output's: it isn't hidden as one."""
    _env(monkeypatch, tmp_path)

    def own_pipe(a):
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")

    monkeypatch.setattr(cli, "cmd_version", own_pipe)
    try:
        cli.main(["version", "--repo"])
    except BrokenPipeError:
        pass
    else:
        raise AssertionError("the command's own BrokenPipeError was hidden")


# A write error.


def test_a_full_disk_is_one_line_on_stderr(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", _Refusing(OSError(errno.ENOSPC, "No space left on device")))
    code = cli.main(["version", "--repo"])
    assert code == 1
    err = capsys.readouterr().err
    assert err == "workflow: couldn't write the output: No space left on device\n"


def test_a_full_disk_at_flush_is_one_line_on_stderr(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", _Refusing(OSError(errno.ENOSPC, "No space left on device"), at_flush=True))
    code = cli.main(["briefing", "verify", "--file", os.devnull])
    assert code != 0
    assert capsys.readouterr().err == "workflow: couldn't write the output: No space left on device\n"


def test_a_full_disk_on_bytes_written_straight_to_the_buffer(monkeypatch, capsys, tmp_path):
    """`workflow pr-template` writes bytes to standard output's buffer: the same one line."""
    _env(monkeypatch, tmp_path)
    raw = _RawRefusing()
    stdout = io.TextIOWrapper(io.BufferedWriter(raw), encoding="utf-8", write_through=True)
    monkeypatch.setattr(sys, "stdout", stdout)
    code = cli.main(["pr-template"])
    raw.refusing = False  # so the fake's own flush, when it is collected, has somewhere to go
    assert code == 1
    assert capsys.readouterr().err.endswith("workflow: couldn't write the output: No space left on device\n")


class _RawRefusing(io.RawIOBase):
    refusing = True

    def writable(self):
        return True

    def write(self, b):
        if self.refusing:
            raise OSError(errno.ENOSPC, "No space left on device")
        return len(b)


def _hook(monkeypatch, tmp_path, stdout, name="repair"):
    """`cli.main(["hook", name])` in a ticket session of a set-up project, the event `{}` on standard input."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setenv("WORKFLOW_ROLE", "ticket")
    (tmp_path / ".claude/workflow").mkdir(parents=True)
    (tmp_path / ".claude/workflow/profile.toml").write_text('[project]\nname = "demo"\nrepo = "acme/demo"\n', encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"{}"), encoding="utf-8"))
    monkeypatch.setattr(sys, "stdout", stdout)
    return cli.main(["hook", name])


def test_a_hooks_full_disk_is_one_line_on_stderr(monkeypatch, capsys, tmp_path):
    """A hook catches its own failures, but not standard output's: they reach `main`."""
    code = _hook(monkeypatch, tmp_path, _Refusing(OSError(errno.ENOSPC, "No space left on device")))
    assert code == 1
    assert capsys.readouterr().err == "workflow: couldn't write the output: No space left on device\n"


def test_a_hooks_closed_pipe_ends_quietly(monkeypatch, capsys, tmp_path):
    code = _hook(monkeypatch, tmp_path, _Refusing(BrokenPipeError(errno.EPIPE, "Broken pipe")))
    assert code == 141
    assert capsys.readouterr().err == ""


def test_a_hooks_own_failure_is_still_its_own_line(monkeypatch, capsys, tmp_path):
    """The other side: a hook's own error is still caught and named, as before."""

    def boom(event):
        raise RuntimeError("boom")

    monkeypatch.setitem(cli.HOOKS, "repair", boom)
    code = _hook(monkeypatch, tmp_path, io.StringIO())
    assert code == 1
    assert capsys.readouterr().err == "workflow repair hook failed (RuntimeError: boom); it did nothing this time\n"


# An output that can't take a character.


def _ascii(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path)
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="ascii", errors="strict", newline="\n")
    monkeypatch.setattr(sys, "stdout", out)
    return out, raw


def test_doctor_under_strict_ascii_escapes_and_keeps_its_exit_code(monkeypatch, capsys, tmp_path):
    out, raw = _ascii(monkeypatch, tmp_path)
    code = cli.main(["doctor"])
    out.flush()
    err = capsys.readouterr().err
    assert "Traceback" not in err and "UnicodeEncodeError" not in err
    assert code == 0
    text = raw.getvalue().decode("ascii")
    assert "\\xa7" in text  # doctor's `§`, the character the audit's traceback named


def test_out_under_strict_ascii_escapes(monkeypatch, capsys, tmp_path):
    """#843: merge-check's text, and every other command's, prints through `_out`."""
    out, raw = _ascii(monkeypatch, tmp_path)
    monkeypatch.setattr(cli, "cmd_version", lambda a: cli._out("a … b → .claude/é😀中.md") or 0)
    assert cli.main(["version", "--repo"]) == 0
    out.flush()
    assert raw.getvalue().decode("ascii") == "a \\u2026 b \\u2192 .claude/\\xe9\\U0001f600\\u4e2d.md\n"


def _own_handler(monkeypatch, tmp_path, encoding, errors, text):
    """Run a command printing `text` through `cli.main` into an output with its own error handler; its bytes."""
    _env(monkeypatch, tmp_path)
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding=encoding, errors=errors, newline="\n")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(cli, "cmd_version", lambda a: cli._out(text) or 0)
    assert cli.main(["version", "--repo"]) == 0
    out.flush()
    return raw.getvalue()


def test_an_output_with_its_own_replace_handler_keeps_it(monkeypatch, capsys, tmp_path):
    """`PYTHONIOENCODING=ascii:replace`: the output's own `?`, not a backslash escape."""
    assert _own_handler(monkeypatch, tmp_path, "ascii", "replace", "a \u00a7 b") == b"a ? b\n"


def test_an_output_with_its_own_surrogateescape_handler_keeps_it(monkeypatch, capsys, tmp_path):
    """UTF-8 mode or a POSIX locale: a byte read from a file name is written back as that byte."""
    assert _own_handler(monkeypatch, tmp_path, "utf-8", "surrogateescape", "a \udcff b") == b"a \xff b\n"


MERGE_NAME = ".claude/\u00e9\U0001f600\u4e2d.md"
MERGE_ESCAPED = ".claude/\\xe9\\U0001f600\\u4e2d.md"


def _merge_check_args(root) -> list[str]:
    """merge-check's files for a pull request that changes the kit file `MERGE_NAME`, every other rule holding."""
    import test_merge_check as mc

    (root / ".claude/workflow").mkdir(parents=True)
    (root / ".claude/workflow/profile.toml").write_text(
        mc.PROFILE.format(owner="owner", checks='["tests"]', none="false", ruleset=""), encoding="utf-8")
    data = mc.inputs()
    data["files"] = [{"filename": "src/app.py"}, {"filename": MERGE_NAME}]
    args = ["merge-check"]
    for name in mc.FLAGS:
        (root / f"{name}.json").write_text(json.dumps(data[name]), encoding="utf-8")
        args += [f"--{name}", str(root / f"{name}.json")]
    return args


def test_merge_check_under_strict_ascii_escapes(monkeypatch, capsys, tmp_path):
    """#843: merge-check's text, naming a kit file ASCII can't take, through `cli.main`."""
    out, raw = _ascii(monkeypatch, tmp_path)
    monkeypatch.setenv("WORKFLOW_EXPERIENCE", "developer")
    assert cli.main(_merge_check_args(tmp_path)) == 0
    out.flush()
    err = capsys.readouterr().err
    assert "Traceback" not in err and "UnicodeEncodeError" not in err
    assert MERGE_ESCAPED in raw.getvalue().decode("ascii")


def test_merge_check_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    p = subprocess.run([sys.executable, "-B", str(CLI), *_merge_check_args(tmp_path)], cwd=tmp_path, capture_output=True,
                       timeout=120, env=_subenv(tmp_path, PYTHONIOENCODING="ascii", WORKFLOW_EXPERIENCE="developer"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr
    assert MERGE_ESCAPED in p.stdout.decode("ascii")


def test_utf8_output_is_unchanged(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="utf-8", errors="strict", newline="\n")
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(cli, "cmd_version", lambda a: cli._out("a … b → é😀") or 0)
    assert cli.main(["version", "--repo"]) == 0
    out.flush()
    assert raw.getvalue().decode("utf-8") == "a … b → é😀\n"


def test_main_leaves_standard_output_as_it_found_it(monkeypatch, capsys, tmp_path):
    out, _ = _ascii(monkeypatch, tmp_path)
    cli.main(["version", "--repo"])
    assert sys.stdout is out


def test_doctor_under_pythonioencoding_ascii_strict_as_a_subprocess(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), "doctor"], cwd=tmp_path, capture_output=True, timeout=120,
                       env=_subenv(tmp_path, PYTHONIOENCODING="ascii:strict"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr
    assert "\\xa7" in p.stdout.decode("ascii")


def test_adopt_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    """#876: adopt's summary, whose CODEOWNERS line holds `→`."""
    copy = _starter(tmp_path / "copy")
    p = subprocess.run([sys.executable, "-B", str(CLI), "adopt", "--owner=ada", "--repo=ada/my-notes", "--name=My Notes!"],
                       cwd=copy, capture_output=True, timeout=120, env=_subenv(copy, PYTHONIOENCODING="ascii"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr
    assert "Changed .github/CODEOWNERS: @old-owner \\u2192 @ada" in p.stdout.decode("ascii").splitlines()


def test_adopts_refusal_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    """#876: the refusal goes to standard error, which Python always writes with backslash escapes."""
    copy = _starter(tmp_path / "copy")
    p = subprocess.run([sys.executable, "-B", str(CLI), "adopt", "--owner=ada", "--repo=ada/caf\u00e9", "--name=x"],
                       cwd=copy, capture_output=True, timeout=120, env=_subenv(copy, PYTHONIOENCODING="ascii"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 1
    assert p.stderr.decode("ascii").startswith("workflow adopt: ")


def test_the_changelog_notes_it_and_version_is_not_bumped():
    note = entry("#328, with #838, #843 and #876")
    assert "closed pipe" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_cli_output_errors.py" in note
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_architecture_page_gives_one_rule_for_printing():
    """The `_print_text` line and the `_Stdout` line agree: inside `main` a command prints as it likes."""
    lines = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    text = next(l for l in lines if l.startswith("- `_print_text`: in `cli.py`"))
    stdout = next(l for l in lines if l.startswith("- `_Stdout`: in `cli.py`"))
    assert "calls it rather than printing directly" not in text
    assert "`_Stdout`" in text and "a stream `main` doesn't wrap" in text
    assert "A command prints as it likes" in stdout
