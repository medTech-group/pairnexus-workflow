"""The evidence report fits one GitHub comment (#958): over-long lines in a
failing shard's "Likely cause" and tail are cut, saying how much, and when the
report is still too long, details blocks go from the last, saying so. The first
line, which `merge-check` reads, never changes."""

import subprocess
import sys
from pathlib import Path

from conftest import git

from workflow import evidence
from workflow.profile import parse

KIT = Path(__file__).resolve().parents[1]
LIMIT = 65_536  # what GitHub allows in one comment
LONG = 200_000


def _prof(suites=("unit",)):
    return parse(
        {"project": {"name": "d", "repo": "a/d"}, "commands": {"suite": [{"name": n, "run": "pytest {files} -q", "files": "tests/test_*.py"} for n in suites]}},
        Path("."),
    )


def _failing(index=0, suite="unit", long_lines=1, width=LONG):
    word = "x" * width
    error = f"ERROR tests/test_g.py::test_long[{word}] - OSError: [Errno 7] Argument list too long: 'git'"
    tail = "\n".join(["..F", *[error] * long_lines, "=== 1 passed, 3 errors in 1.0s ==="])
    return evidence.ShardResult(
        suite=suite,
        index=index,
        files=["tests/test_g.py"],
        exit=1,
        passed=1,
        failed=0,
        skipped=0,
        errors=3,
        seconds=1.0,
        tail=tail,
        log=f".workflow/evidence/abc/{suite}-{index:03d}.1.log",
        causes=[error] * long_lines,
    )


def _size(md: str) -> int:
    return len(md.encode("utf-8"))


SHA = "a" * 40


def test_a_failing_shard_with_a_200000_character_line_fits_one_comment():
    prof = _prof()
    ok, md = evidence.report(SHA, prof, [_failing()])
    assert not ok
    assert len(md) <= LIMIT and _size(md) <= LIMIT, len(md)
    assert md.splitlines()[0] == evidence.headline(SHA, False)
    # Each cut line keeps its start and says how many characters were cut.
    assert "ERROR tests/test_g.py::test_long[xxx" in md
    assert "characters cut" in md
    cut = [line for line in md.splitlines() if "characters cut" in line]
    assert cut and all(len(line) < 1_000 for line in cut)
    # The details block stays, its cause lines cut: nothing was left out.
    assert "Left out" not in md and "Likely cause:" in md
    assert md.rstrip().endswith(evidence.AGENT_MARKER)


def test_a_likely_cause_line_is_cut_at_300_characters_saying_how_many():
    assert evidence.causes("Error: " + "x" * 993) == ["Error: " + "x" * 293 + " … (700 characters cut)"]
    assert evidence.causes("Error: " + "x" * 293) == ["Error: " + "x" * 293]


def test_the_cut_counts_the_characters_it_cut():
    line = "y" * 1_234
    assert evidence._cut(line) == "y" * evidence.LINE_MAX + f" … ({1_234 - evidence.LINE_MAX:,} characters cut)"
    assert evidence._cut("short") == "short"
    assert evidence._cut("y" * evidence.LINE_MAX) == "y" * evidence.LINE_MAX


def test_the_cut_says_character_when_one_was_cut():
    assert evidence._cut("y" * (evidence.LINE_MAX + 1)).endswith(" … (1 character cut)")
    assert evidence._cut("y" * (evidence.LINE_MAX + 2)).endswith(" … (2 characters cut)")


def test_the_first_line_is_the_one_a_short_report_has():
    prof = _prof()
    _, short = evidence.report(SHA, prof, [_failing(width=10)])
    _, long = evidence.report(SHA, prof, [_failing()])
    assert long.splitlines()[0] == short.splitlines()[0]


def test_a_report_that_fits_is_left_as_it_was():
    prof = _prof()
    r = _failing(width=10)
    _, md = evidence.report(SHA, prof, [r])
    assert "characters cut" not in md and "Left out" not in md and "cut here" not in md
    assert r.tail in md


def test_a_short_tail_under_the_suite_line_is_cut_too():
    prof = _prof()
    _, md = evidence.report(SHA, prof, [_failing()])
    suite_tail = md.split("<details>")[0]
    assert "characters cut" in suite_tail and len(suite_tail) < 10_000


def test_details_go_from_the_last_when_the_report_is_still_too_long(monkeypatch):
    # Lines just under the cut, so only dropping details can make it fit.
    monkeypatch.setattr(evidence, "LINE_MAX", 5_000)
    prof = _prof()
    results = [_failing(index=i, long_lines=5, width=4_000) for i in range(3)]
    ok, md = evidence.report(SHA, prof, results)
    assert not ok
    assert _size(md) <= LIMIT, _size(md)
    assert md.splitlines()[0] == evidence.headline(SHA, False)
    assert "unit shard 0 (exit 1)" in md  # the first stays
    assert "unit shard 2 (exit 1)" not in md  # the last went first
    assert "Left out to fit one GitHub comment" in md and "unit shard 2 (full output" in md and "unit-002.1.log" in md
    assert md.count("<details>") == md.count("</details>")
    assert md.rstrip().endswith(evidence.AGENT_MARKER)


def test_a_report_too_long_without_its_details_is_cut_and_says_so(monkeypatch):
    monkeypatch.setattr(evidence, "LINE_MAX", 20_000)
    prof = _prof(suites=[f"s{i}" for i in range(8)])
    results = [_failing(suite=f"s{i}", long_lines=5, width=15_000) for i in range(8)]
    ok, md = evidence.report(SHA, prof, results)
    assert not ok
    assert _size(md) <= LIMIT, _size(md)
    assert md.splitlines()[0] == evidence.headline(SHA, False)
    assert "cut here" in md
    assert md.rstrip().endswith(evidence.AGENT_MARKER)
    # No code block is left open above the note.
    body = md.split("cut here")[0]
    assert sum(1 for line in body.splitlines() if line.strip().startswith("```")) % 2 == 0


def test_a_shard_that_prints_a_200000_character_line_reports_within_one_comment(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_a.py").write_text("")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@e")
    git(tmp_path, "config", "user.name", "t")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "x")
    run = f"{sys.executable} -c \"print('Error: ' + 'x' * {LONG}); print('1 passed, 1 error in 0.1s'); raise SystemExit(1)\" {{files}}"
    prof = parse({"project": {"name": "d", "repo": "a/d"}, "commands": {"suite": [{"name": "u", "run": run, "files": "tests/test_*.py"}]}}, tmp_path)
    sha, res = evidence.collect(prof, tmp_path)
    ok, md = evidence.report(sha, prof, res)
    assert not ok and _size(md) <= LIMIT
    assert md.splitlines()[0] == evidence.headline(sha, False)
    assert "Likely cause:" in md and "Error: xxx" in md and "characters cut" in md


def test_the_long_word_cases_have_short_ids():
    p = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_guard_code_commits.py", "-q", "--collect-only", "-k", "long_word"],
        cwd=KIT,
        capture_output=True,
        text=True,
    )
    ids = [line for line in p.stdout.splitlines() if "test_a_long_word_doesnt_slow_the_guard[" in line]
    assert len(ids) == 3 and all(len(i) < 200 for i in ids), [i[:200] for i in ids]
