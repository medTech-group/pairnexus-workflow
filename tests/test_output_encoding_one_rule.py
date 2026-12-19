"""One rule for every `workflow` command's text on an output that can't take a
character (#1067, split out of #328's pull request #1048, with #843 and #876
closed into #328): the text is written as it is, and only where the output's
encoding refuses a character is it written again with each such character as
Python's backslash escape (`\\u2192`). So

- an output that refuses (`PYTHONIOENCODING=ascii`, errors `strict`) gets the
  escapes, never a traceback, and the command's exit code is unchanged;
- an output with its own error handler keeps it: `replace` gives `?`, and a
  UTF-8 `surrogateescape` output (UTF-8 mode, a POSIX locale) gives the raw
  byte a lone surrogate stands for;

every command alike, `status`, `ready` and `protection` (which print through
`cli._print_text`) included. Run through `cli.main` with in-memory streams
(`io.TextIOWrapper` over `io.BytesIO`), and #843's and #876's cases as
subprocesses under `PYTHONIOENCODING=ascii`.
"""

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

TITLE = "Ticket \u2192 caf\u00e9"
MERGE_NAME = ".claude/\u00e9\U0001f600\u4e2d.md"
MERGE_ESCAPED = ".claude/\\xe9\\U0001f600\\u4e2d.md"


def _env(monkeypatch, root):
    monkeypatch.chdir(root)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(root))
    monkeypatch.setenv("WORKFLOW_UPDATE_CHECK", "off")
    for k in ("WORKFLOW_EXPERIENCE", "CLAUDE_CONFIG_DIR", "WORKFLOW_ROLE"):
        monkeypatch.delenv(k, raising=False)


def _subenv(root, **extra) -> dict:
    full = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8", "LC_ALL", "LANG", "LC_CTYPE", "WORKFLOW_ROLE")}
    return {**full, "CLAUDE_PROJECT_DIR": str(root), "WORKFLOW_UPDATE_CHECK": "off", **extra}


def _main(monkeypatch, capsys, argv, encoding, errors) -> tuple[int, bytes]:
    """`cli.main(argv)` with a standard output in `encoding` with the error handler `errors`; its exit code and bytes."""
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding=encoding, errors=errors, newline="\n")
    monkeypatch.setattr(sys, "stdout", out)
    code = cli.main(argv)
    out.flush()
    err = capsys.readouterr().err
    assert "Traceback" not in err and "UnicodeEncodeError" not in err, err
    return code, raw.getvalue()


def _printing(monkeypatch, tmp_path, text):
    """A command (`version --repo`) that prints `text` with plain `print`."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(cli, "cmd_version", lambda a: cli._out(text) or 0)
    return ["version", "--repo"]


def _status(monkeypatch, tmp_path, title) -> list[str]:
    _env(monkeypatch, tmp_path)
    (tmp_path / "issues.json").write_text(json.dumps([{"number": 3, "title": title, "state": "open", "labels": []}]), encoding="utf-8")
    (tmp_path / "prs.json").write_text("[]", encoding="utf-8")
    return ["status", "--issues", "issues.json", "--prs", "prs.json"]


def _ready(monkeypatch, tmp_path, title) -> list[str]:
    _env(monkeypatch, tmp_path)
    issue = {"number": 1, "title": title, "state": "open", "labels": [{"name": "ready-for-agent"}], "body": "Area: notes"}
    (tmp_path / "issues.json").write_text(json.dumps([issue]), encoding="utf-8")
    (tmp_path / "prs.json").write_text("[]", encoding="utf-8")
    return ["ready", "--issues", "issues.json", "--prs", "prs.json"]


def _protection(monkeypatch, tmp_path, base) -> list[str]:
    _env(monkeypatch, tmp_path)
    (tmp_path / "rulesets.json").write_text("[]", encoding="utf-8")
    return ["protection", "--rulesets", "rulesets.json", "--base", base]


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


# An output that refuses: the escapes, the exit code unchanged.


def test_a_report_under_strict_ascii_is_written_with_escapes(monkeypatch, capsys, tmp_path):
    """#328's criterion: `…` and `→` in a report, an ASCII-only strict standard output."""
    argv = _printing(monkeypatch, tmp_path, "a \u2026 b \u2192 c")
    code, raw = _main(monkeypatch, capsys, argv, "ascii", "strict")
    assert code == 0
    assert raw == b"a \\u2026 b \\u2192 c\n"


def test_only_what_the_encoding_refuses_is_escaped(monkeypatch, capsys, tmp_path):
    """cp1252 takes `é` and `…`, and refuses the emoji."""
    argv = _printing(monkeypatch, tmp_path, "caf\u00e9 \u2026 \U0001f600")
    code, raw = _main(monkeypatch, capsys, argv, "cp1252", "strict")
    assert code == 0
    assert raw.decode("cp1252") == "caf\u00e9 \u2026 \\U0001f600\n"


def test_doctors_exit_code_is_unchanged_under_strict_ascii(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    utf8, raw = _main(monkeypatch, capsys, ["doctor"], "utf-8", "strict")
    ascii_, escaped = _main(monkeypatch, capsys, ["doctor"], "ascii", "strict")
    assert ascii_ == utf8
    assert "\u00a7" in raw.decode("utf-8")
    assert escaped.decode("ascii") == raw.decode("utf-8").encode("ascii", "backslashreplace").decode("ascii")


def test_doctor_under_pythonioencoding_ascii_strict_as_a_subprocess(tmp_path):
    p = subprocess.run([sys.executable, "-B", str(CLI), "doctor"], cwd=tmp_path, capture_output=True, timeout=120,
                       env=_subenv(tmp_path, PYTHONIOENCODING="ascii:strict"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr
    assert "\\xa7" in p.stdout.decode("ascii")


def test_utf8_output_is_unchanged(monkeypatch, capsys, tmp_path):
    argv = _printing(monkeypatch, tmp_path, "a \u2026 b \u2192 \u00e9\U0001f600")
    code, raw = _main(monkeypatch, capsys, argv, "utf-8", "strict")
    assert code == 0
    assert raw.decode("utf-8") == "a \u2026 b \u2192 \u00e9\U0001f600\n"


# #843: merge-check's text naming a kit file ASCII can't take.


def test_merge_check_under_strict_ascii_escapes(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    monkeypatch.setenv("WORKFLOW_EXPERIENCE", "developer")
    code, raw = _main(monkeypatch, capsys, _merge_check_args(tmp_path), "ascii", "strict")
    assert code == 0
    assert MERGE_ESCAPED in raw.decode("ascii")


def test_merge_check_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    p = subprocess.run([sys.executable, "-B", str(CLI), *_merge_check_args(tmp_path)], cwd=tmp_path, capture_output=True,
                       timeout=120, env=_subenv(tmp_path, PYTHONIOENCODING="ascii", WORKFLOW_EXPERIENCE="developer"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr
    assert MERGE_ESCAPED in p.stdout.decode("ascii")


# #876: adopt's summary and its refusal.


def test_adopt_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    """The summary's CODEOWNERS line holds `→`."""
    copy = _starter(tmp_path / "copy")
    p = subprocess.run([sys.executable, "-B", str(CLI), "adopt", "--owner=ada", "--repo=ada/my-notes", "--name=My Notes!"],
                       cwd=copy, capture_output=True, timeout=120, env=_subenv(copy, PYTHONIOENCODING="ascii"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 0, p.stderr
    assert "Changed .github/CODEOWNERS: @old-owner \\u2192 @ada" in p.stdout.decode("ascii").splitlines()


def test_adopts_refusal_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    """The refusal, naming a repo ASCII can't take, goes to standard error, which Python writes with backslash escapes."""
    copy = _starter(tmp_path / "copy")
    p = subprocess.run([sys.executable, "-B", str(CLI), "adopt", "--owner=ada", "--repo=ada/caf\u00e9", "--name=x"],
                       cwd=copy, capture_output=True, timeout=120, env=_subenv(copy, PYTHONIOENCODING="ascii"))
    assert b"Traceback" not in p.stderr, p.stderr
    assert p.returncode == 1
    err = p.stderr.decode("ascii")
    assert err.startswith("workflow adopt: ") and "caf\\xe9" in err


# An output with its own error handler keeps it, every command alike.


def test_a_replace_output_keeps_its_question_marks(monkeypatch, capsys, tmp_path):
    """`PYTHONIOENCODING=ascii:replace`: the output's own `?`, not a backslash escape."""
    argv = _printing(monkeypatch, tmp_path, "a \u00a7 b")
    assert _main(monkeypatch, capsys, argv, "ascii", "replace") == (0, b"a ? b\n")


def test_a_surrogateescape_output_keeps_its_raw_byte(monkeypatch, capsys, tmp_path):
    """UTF-8 mode or a POSIX locale: a byte read from a file name is written back as that byte."""
    argv = _printing(monkeypatch, tmp_path, "a \udcff b \u2192")
    assert _main(monkeypatch, capsys, argv, "utf-8", "surrogateescape") == (0, "a \udcff b \u2192\n".encode("utf-8", "surrogateescape"))


def test_a_refused_character_leaves_the_handlers_own_result_for_the_rest(monkeypatch, capsys, tmp_path):
    """ASCII with `surrogateescape`: the output takes `\\udcff` as its raw byte and refuses `→`. Only `→` is escaped."""
    argv = _printing(monkeypatch, tmp_path, "a \udcff \u2192")
    assert _main(monkeypatch, capsys, argv, "ascii", "surrogateescape") == (0, b"a \xff \\u2192\n")


def test_a_utf8_surrogateescape_output_escapes_only_the_surrogate_it_refuses(monkeypatch, capsys, tmp_path):
    """`\\udcff` is a byte the handler writes back; `\\ud800` is none, so it alone is escaped."""
    argv = _printing(monkeypatch, tmp_path, "\udcff \ud800")
    assert _main(monkeypatch, capsys, argv, "utf-8", "surrogateescape") == (0, b"\xff \\ud800\n")


def test_a_strict_output_still_escapes_every_character_it_refuses(monkeypatch, capsys, tmp_path):
    """The other side: a strict ASCII output takes neither `\\udcff` nor `→`, so both are escaped."""
    argv = _printing(monkeypatch, tmp_path, "a \udcff \u2192")
    assert _main(monkeypatch, capsys, argv, "ascii", "strict") == (0, b"a \\udcff \\u2192\n")


def test_status_under_replace(monkeypatch, capsys, tmp_path):
    code, raw = _main(monkeypatch, capsys, _status(monkeypatch, tmp_path, TITLE), "ascii", "replace")
    assert code == 0
    lines = raw.decode("ascii").splitlines()
    assert "- #3 Ticket ? caf?" in lines
    assert "\\u2192" not in raw.decode("ascii")


def test_status_under_surrogateescape_writes_its_text_as_it_is(monkeypatch, capsys, tmp_path):
    """`status` shows a title's lone surrogate as its escape itself (#774), before any output sees it; the rest of its
    text, `→` and `é`, the output takes as it is, nothing escaped on the way."""
    code, raw = _main(monkeypatch, capsys, _status(monkeypatch, tmp_path, TITLE + " \udcff"), "utf-8", "surrogateescape")
    assert code == 0
    assert "- #3 Ticket \u2192 caf\u00e9 \\udcff" in raw.decode("utf-8").splitlines()


def test_ready_under_replace(monkeypatch, capsys, tmp_path):
    code, raw = _main(monkeypatch, capsys, _ready(monkeypatch, tmp_path, TITLE), "ascii", "replace")
    assert code == 0
    assert raw.decode("ascii").splitlines() == ["READY #1 [notes] Ticket ? caf?", "start now: #1"]


def test_ready_under_surrogateescape_writes_its_text_as_it_is(monkeypatch, capsys, tmp_path):
    """`ready` shows a title's lone surrogate as its escape itself (#785), before any output sees it; the rest of its text,
    `→` and `é`, the output takes as it is, nothing escaped on the way."""
    code, raw = _main(monkeypatch, capsys, _ready(monkeypatch, tmp_path, TITLE + " \udcff"), "utf-8", "surrogateescape")
    assert code == 0
    assert raw.decode("utf-8").splitlines()[0] == "READY #1 [notes] Ticket \u2192 caf\u00e9 \\udcff"


def test_protection_under_replace(monkeypatch, capsys, tmp_path):
    code, raw = _main(monkeypatch, capsys, _protection(monkeypatch, tmp_path, "m\u00e4in"), "ascii", "replace")
    assert code == 0
    assert raw.decode("ascii").splitlines()[0] == "m?in is not protected:"


def test_protection_under_surrogateescape_writes_its_text_as_it_is(monkeypatch, capsys, tmp_path):
    """`protection` refuses a branch name holding a lone surrogate (it isn't a branch name); one in UTF-8 the output takes
    as it is."""
    code, raw = _main(monkeypatch, capsys, _protection(monkeypatch, tmp_path, "m\u00e4in\u2192"), "utf-8", "surrogateescape")
    assert code == 0
    assert raw.decode("utf-8").splitlines()[0] == "m\u00e4in\u2192 is not protected:"


def test_status_under_pythonioencoding_ascii_replace_as_a_subprocess(tmp_path):
    (tmp_path / "issues.json").write_text(json.dumps([{"number": 3, "title": TITLE, "state": "open", "labels": []}]), encoding="utf-8")
    (tmp_path / "prs.json").write_text("[]", encoding="utf-8")
    p = subprocess.run([sys.executable, "-B", str(CLI), "status", "--issues", "issues.json", "--prs", "prs.json"], cwd=tmp_path,
                       capture_output=True, timeout=120, env=_subenv(tmp_path, PYTHONIOENCODING="ascii:replace"))
    assert p.returncode == 0, p.stderr
    assert "- #3 Ticket ? caf?" in p.stdout.decode("ascii").splitlines()


# argparse's help, printed while `main` reads the arguments, follows the same rule.


def _help(monkeypatch, capsys, argv, encoding, errors) -> tuple[int, bytes]:
    """`cli.main(argv)` for a `--help`, which argparse ends with `SystemExit`; its code and the output's bytes."""
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding=encoding, errors=errors, newline="\n")
    monkeypatch.setattr(sys, "stdout", out)
    try:
        cli.main(argv)
        code = None
    except SystemExit as e:
        code = e.code
    assert sys.stdout is out  # left as it was found
    out.flush()
    err = capsys.readouterr().err
    assert "Traceback" not in err and "UnicodeEncodeError" not in err, err
    return code, raw.getvalue()


def test_help_under_strict_ascii_is_written_with_escapes(monkeypatch, capsys, tmp_path):
    """merge-check's help holds `§`, as `workflow --help`'s does: escaped, and argparse's exit 0 kept."""
    _env(monkeypatch, tmp_path)
    for argv in (["merge-check", "--help"], ["--help"]):
        code, raw = _help(monkeypatch, capsys, argv, "ascii", "strict")
        assert code == 0, argv
        assert "\\xa7" in raw.decode("ascii"), argv


def test_help_under_replace_keeps_its_question_marks(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    code, raw = _help(monkeypatch, capsys, ["merge-check", "--help"], "ascii", "replace")
    assert code == 0
    assert "?" in raw.decode("ascii") and "\\xa7" not in raw.decode("ascii")


def test_a_usage_error_still_exits_2_and_leaves_standard_output_as_it_was(monkeypatch, capsys, tmp_path):
    _env(monkeypatch, tmp_path)
    code, raw = _help(monkeypatch, capsys, ["merge-check", "--no-such-flag"], "ascii", "strict")
    assert (code, raw) == (2, b"")


def test_help_with_no_standard_output_ends_as_before(monkeypatch, capsys, tmp_path):
    """`sys.stdout` None (#1066): argparse's exit 0, no traceback, and `sys.stdout` None again after."""
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(sys, "stdout", None)
    try:
        cli.main(["--help"])
        code = None
    except SystemExit as e:
        code = e.code
    assert code == 0
    assert sys.stdout is None
    assert "Traceback" not in capsys.readouterr().err


def test_help_under_pythonioencoding_ascii_as_a_subprocess(tmp_path):
    for args in (["--help"], ["merge-check", "--help"]):
        p = subprocess.run([sys.executable, "-B", str(CLI), *args], cwd=tmp_path, capture_output=True, timeout=120,
                           env=_subenv(tmp_path, PYTHONIOENCODING="ascii"))
        assert b"Traceback" not in p.stderr, p.stderr
        assert p.returncode == 0, (args, p.stderr)
        assert "\\xa7" in p.stdout.decode("ascii"), args


# `_print_text` on a stream `main` doesn't wrap follows the same rule.


def test_print_text_on_an_unwrapped_strict_stream_escapes():
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="ascii", errors="strict", newline="\n")
    cli._print_text(TITLE, file=out)
    out.flush()
    assert raw.getvalue() == b"Ticket \\u2192 caf\\xe9\n"


def test_print_text_on_an_unwrapped_replace_stream_keeps_its_handler():
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="ascii", errors="replace", newline="\n")
    cli._print_text(TITLE, file=out)
    out.flush()
    assert raw.getvalue() == b"Ticket ? caf?\n"


def test_print_text_on_an_unwrapped_surrogateescape_stream_keeps_its_raw_byte():
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="utf-8", errors="surrogateescape", newline="\n")
    cli._print_text("a \udcff b", file=out)
    out.flush()
    assert raw.getvalue() == b"a \xff b\n"


def test_print_text_on_an_unwrapped_stream_escapes_only_what_its_handler_refuses():
    raw = io.BytesIO()
    out = io.TextIOWrapper(raw, encoding="ascii", errors="surrogateescape", newline="\n")
    cli._print_text("a \udcff \u2192", file=out)
    out.flush()
    assert raw.getvalue() == b"a \xff \\u2192\n"


def test_print_text_with_no_standard_output_takes_nothing(monkeypatch):
    """`sys.stdout` None outside `main` (descriptor 1 closed at start): nothing, as `print` does."""
    monkeypatch.setattr(sys, "stdout", None)
    cli._print_text(TITLE)


def test_print_text_on_a_stream_naming_no_encoding_takes_it_as_it_is():
    buf = io.StringIO()
    cli._print_text(TITLE + " \U0001f600", file=buf)
    assert buf.getvalue() == TITLE + " \U0001f600\n"


# The page and the changelog.


def test_the_architecture_page_gives_one_rule():
    """The rule is said once, on its own helper's line, and `_Stdout` and `_print_text` each point to it."""
    lines = (KIT / "docs/architecture/scripts--workflow.md").read_text(encoding="utf-8").splitlines()
    rule = next(l for l in lines if l.startswith("- `_write_text`: in `cli.py`"))
    text = next(l for l in lines if l.startswith("- `_print_text`: in `cli.py`"))
    stdout = next(l for l in lines if l.startswith("- `_Stdout`: in `cli.py`"))
    assert "`replace`" in rule and "`surrogateescape`" in rule and "exit code" in rule
    assert "`_write_text`" in text and "`_write_text`" in stdout
    assert "calls it rather than printing directly" not in text


def test_the_changelog_notes_it_and_version_is_not_bumped():
    note = entry("#1067")
    assert "`PYTHONIOENCODING=ascii:replace`" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_output_encoding_one_rule.py" in note
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()
