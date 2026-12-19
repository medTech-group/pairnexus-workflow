"""The `workflow` CLI never ends in a traceback because of where its output
goes (#328, with #838 closed into it): `cli.main` writes every command's
standard output through one path, so

- a closed pipe ends the command quietly, exit 141 (128 + SIGPIPE, as a shell
  reports a command a closed pipe stopped);
- any other write error (a full disk) is one line on standard error, exit 1.

Run through `cli.main` with standard output replaced, and as subprocesses
with the case the audit reproduced (`workflow doctor` into a closed pipe).
"""

import errno
import io
import json
import os
import subprocess
import sys

import pytest

from changelog_notes import entry, released
from conftest import KIT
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


def _buffered(root) -> dict:
    """`_subenv` as a user runs the CLI, `PYTHONUNBUFFERED` unset, so a short text waits in the buffer."""
    return {k: v for k, v in _subenv(root).items() if k != "PYTHONUNBUFFERED"}


def _closed_pipe(root, *args, env=None) -> subprocess.CompletedProcess:
    """The command run with standard output a pipe whose reader closed before it began."""
    r, w = os.pipe()
    os.close(r)
    try:
        return subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=root, env=env or _subenv(root),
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


def test_no_standard_output_is_left_alone(monkeypatch, capsys, tmp_path):
    """No worse than before #328: a descriptor 1 closed at start leaves `sys.stdout` None, `print` writes nothing,
    and `main` never wraps None itself, leaving `sys.stdout` None after. Every command with no standard output,
    which `main` gives `_Nowhere`, is in `tests/test_no_standard_output.py` (#1066)."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", None)
    assert cli.main(["version", "--repo"]) == 0
    assert sys.stdout is None
    assert capsys.readouterr().err == ""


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


# argparse's help, which ends in `SystemExit` before the command runs (#1067).

HELPS = (["--help"], ["-h"], ["version", "--help"], ["profile", "--help"], ["merge-check", "--help"], ["vendor", "verify", "--help"])


def _main(argv):
    """`cli.main(argv)`'s exit code, argparse's `SystemExit` taken as one."""
    try:
        return cli.main(argv)
    except SystemExit as e:
        return e.code


def test_help_into_a_closed_pipe_ends_quietly(monkeypatch, capsys, tmp_path):
    """Help held in the buffer meets the closed pipe when `main` flushes it, not at exit, at write as at flush."""
    _env(monkeypatch, tmp_path)
    for argv in HELPS:
        for at_flush in (False, True):
            out = _Refusing(BrokenPipeError(errno.EPIPE, "Broken pipe"), at_flush=at_flush)
            monkeypatch.setattr(sys, "stdout", out)
            assert (_main(argv), capsys.readouterr().err) == (141, ""), (argv, at_flush)
            assert sys.stdout is out


def test_help_onto_a_full_disk_is_one_line_on_stderr(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    for argv in HELPS:
        for at_flush in (False, True):
            monkeypatch.setattr(sys, "stdout", _Refusing(OSError(errno.ENOSPC, "No space left on device"), at_flush=at_flush))
            assert (_main(argv), capsys.readouterr().err) == (1, "workflow: couldn't write the output: No space left on device\n"), (argv, at_flush)


def test_a_usage_error_into_a_closed_pipe_still_exits_2(monkeypatch, capsys, tmp_path):
    """The other side: a usage error writes nothing to standard output, so flushing it leaves argparse's exit 2."""
    _env(monkeypatch, tmp_path)
    for at_flush in (False, True):
        out = _Refusing(BrokenPipeError(errno.EPIPE, "Broken pipe"), at_flush=at_flush)
        monkeypatch.setattr(sys, "stdout", out)
        assert _main(["version", "--no-such-flag"]) == 2
        assert "--no-such-flag" in capsys.readouterr().err
        assert sys.stdout is out


def test_help_into_a_closed_pipe_as_a_subprocess(tmp_path):
    """With `PYTHONUNBUFFERED` unset, as users run it: a short help as a long one, 141 quietly."""
    for args in HELPS:
        p = _closed_pipe(tmp_path, *args, env=_buffered(tmp_path))
        assert (p.returncode, p.stderr.decode()) == (141, ""), args


@pytest.mark.skipif(not os.path.exists("/dev/full"), reason="needs /dev/full")
def test_help_onto_a_full_disk_as_a_subprocess(tmp_path):
    for args in HELPS:
        with open("/dev/full", "wb") as full:
            p = subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=tmp_path, env=_buffered(tmp_path),
                               stdout=full, stderr=subprocess.PIPE, timeout=120)
        assert (p.returncode, p.stderr.decode()) == (1, "workflow: couldn't write the output: No space left on device\n"), args


def test_the_page_and_the_changelog_say_help_meets_a_failing_output():
    lines = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    stdout = next(l for l in lines if l.startswith("- `_Stdout`: in `cli.py`"))
    assert "when argparse ends with `SystemExit`" in stdout
    note = entry("#1067")
    assert "every command's `--help` into a closed pipe now exit 141 quietly" in note
    assert "tests/test_cli_output_errors.py" in note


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


def test_main_leaves_standard_output_as_it_found_it(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    cli.main(["version", "--repo"])
    assert sys.stdout is out


def test_the_changelog_notes_it_and_version_is_not_bumped():
    note = entry("#328, with #838")
    assert "closed pipe" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_cli_output_errors.py" in note
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelogs_closed_pipe_example_is_one_that_exits_141():
    """Doctor's short report fits in the pipe's buffer, so `workflow doctor | head -1` exits 0: exit 141 is
    for a reader that closes before the output is all written, as `workflow ready`'s long list into `head -1`."""
    note = entry("#328, with #838")
    assert "`workflow doctor | head -1`" not in note
    assert "a reader that closes before the output is all written" in note
    assert "`workflow ready … | head -1`" in note


def test_the_architecture_page_leaves_escaping_to_print_text():
    """#1067 gave the page one rule, `_write_text`'s: the `_print_text` and `_Stdout` lines name it rather than
    each giving their own, and neither tells a command to print through `_print_text`."""
    lines = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    text = next(l for l in lines if l.startswith("- `_print_text`: in `cli.py`"))
    stdout = next(l for l in lines if l.startswith("- `_Stdout`: in `cli.py`"))
    assert "calls it rather than printing directly" not in text
    assert "through `_write_text`" in text and "through `_write_text`" in stdout
    assert "backslash escape" not in text and "backslash escape" not in stdout
