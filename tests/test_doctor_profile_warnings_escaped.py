"""#869: doctor's `kit.profile` line shows `profile check`'s warnings escaped.

`workflow profile check` prints each warning through
`issues.escape_unprintable` (#856). Doctor's `kit.profile` line repeats those
warnings in its developer words, and shows each through `doctor._printable`
too, so a value from the profile (a suite's, a package's or an area's name, a
`project.rules` entry) or a tracked file's name that a warning quotes reads
escaped, on the line's one line, in doctor's text and its JSON alike.
Seam: `workflow doctor` (text and `--json`) in a temporary project."""

import json
import os
import shutil
import subprocess

import pytest

from changelog_notes import since_0110
from test_doctor import _bin, _doctor, _entries, _line, _prof, _project
from workflow import doctor

ESC, CR, NL = chr(0x1B), chr(0x0D), chr(0x0A)
DEV = {"WORKFLOW_EXPERIENCE": "developer"}


def _plain(text):
    """No character a terminal would act on: no ESC or CR, and no line feed
    beyond the ones that end the report's own lines."""
    return ESC not in text and CR not in text and all(c.isprintable() or c == NL for c in text)


def _checked(tmp_path, root, shown, path=None):
    """Doctor's `kit.profile` line, in its JSON and its text, with `shown`
    (the escaped form) in it and nothing raw."""
    line = _line(tmp_path, root, "kit.profile", env=DEV, path=path)
    assert line["status"] == "note", line
    assert shown in line["message"], line["message"]
    assert ESC not in line["message"] and CR not in line["message"] and NL not in line["message"], line["message"]
    p = _doctor(tmp_path, root, env=DEV, path=path)
    assert p.returncode == 0, p.stderr
    assert _plain(p.stdout), p.stdout
    entry = next(e for e in _entries(p.stdout) if "profile check" in e and "warns" in e)
    assert shown in entry, entry
    # The note stays one entry: nothing after it starts a line of its own.
    assert not any(ln.startswith(("red", "x", "evil")) for ln in p.stdout.splitlines()), p.stdout
    p = _doctor(tmp_path, root, "--json", env=DEV, path=path)
    assert p.returncode == 0, p.stderr
    assert ESC not in p.stdout and CR not in p.stdout
    return line


@pytest.mark.parametrize("tail, shown", [
    pytest.param('[[commands.suite]]\nname = "u\\u001b[31mred\\rx"\nrun = "pytest {files}"\nfiles = "nothing/*.py"\n',
                 "commands.suite u\\u001b[31mred\\rx:", id="suite"),
    pytest.param('[[commands.package]]\nname = "w\\u001b]0;x\\u0007\\nevil"\npath = "nothing/**"\ntest_file = "t {file}"\n',
                 "commands.package w\\u001b]0;x\\u0007\\nevil:", id="package"),
    pytest.param('[areas]\n"a\\u001b[2Jb\\nevil" = ["nothing/**"]\n',
                 "areas.a\\u001b[2Jb\\nevil:", id="area"),
])
def test_a_name_in_the_profile_is_shown_escaped(tmp_path, tail, shown):
    root = _project(tmp_path, profile=_prof('experience = "developer"\nruleset = true\n', tail))
    _checked(tmp_path, root, shown)


def test_a_rules_entry_is_shown_escaped(tmp_path):
    root = _project(tmp_path, profile=_prof('experience = "developer"\nruleset = true\nrules = ["docs/\\u001b[31mred\\r\\nevil.md"]\n'))
    _checked(tmp_path, root, "project.rules: docs/\\u001b[31mred\\r\\nevil.md doesn't exist")


def test_a_tracked_files_name_in_code_and_protected_paths_is_shown_escaped(tmp_path):
    guard = '[guard]\ncode_writers = "any"\ncode_paths = ["src/**"]\nprotected_paths = [".claude/**", ".github/workflows/**", "src/**"]\n'
    root = _project(tmp_path, profile=_prof('experience = "developer"\nruleset = true\n', guard))
    (root / "src").mkdir()
    (root / "src" / f"a{ESC}[31mred{CR}{NL}evil.py").write_text("x\n")
    for cmd in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", *cmd], cwd=root, check=True, capture_output=True)
    # Doctor's PATH holds fakes; the profile check needs the real `git`.
    bin_dir = _bin(tmp_path)
    os.symlink(shutil.which("git"), bin_dir / "git")
    _checked(tmp_path, root, "src/a\\u001b[31mred\\r\\nevil.py", path=bin_dir)


def test_an_ordinary_warning_reads_as_before(tmp_path):
    root = _project(tmp_path, profile=_prof('experience = "developer"\nruleset = true\nrules = ["docs/missing.md"]\n'))
    line = _line(tmp_path, root, "kit.profile", env=DEV)
    assert line["message"] == "`profile check` warns: project.rules: docs/missing.md doesn't exist (from 'docs/missing.md')."


# The same raw repeating in doctor's other lines: a value from the profile that
# `profile.parse` takes as it is, such as the base branch's name, which many
# lines name, reads escaped in every one of them.


def test_the_base_branchs_name_is_shown_escaped_in_every_line(tmp_path):
    root = _project(tmp_path, profile=_prof('experience = "developer"\nruleset = true\nbase_branch = "ma\\u001b[31min\\rx"\n'))
    p = _doctor(tmp_path, root, env=DEV)
    assert p.returncode == 0, p.stderr
    assert _plain(p.stdout), p.stdout
    assert "`ma\\u001b[31min\\rx`" in p.stdout, p.stdout
    p = _doctor(tmp_path, root, "--json", env=DEV)
    assert p.returncode == 0, p.stderr
    said = [ln[k] for ln in json.loads(p.stdout)["lines"] for k in ("message", "fix") if ln[k]]
    assert any("ma\\u001b[31min\\rx" in s for s in said), said
    assert not any(ESC in s or CR in s or NL in s for s in said), said


def test_doctors_words_hold_their_text_escaped():
    w = doctor.Words(f"a{ESC}[2Jb{NL}c", f"d{CR}e")
    assert (w.new, w.developer) == ("a\\u001b[2Jb\\nc", "d\\re")
    assert doctor.Words(w.new, w.developer) == w  # escaping again changes nothing
    assert doctor.Words("Plain text, café …", "`x`") == doctor.Words("Plain text, café …", "`x`")
    assert doctor.Words("Plain text, café …", "`x`").new == "Plain text, café …"


def test_the_changelog_notes_it():
    notes = since_0110()
    assert "**Doctor escapes the profile check warnings it repeats** (#869" in notes
    assert "tests/test_doctor_profile_warnings_escaped.py" in notes
