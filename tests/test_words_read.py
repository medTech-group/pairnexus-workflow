"""A test fails when the words a session reads on a path go up (#902, ADR 0003 item 10).

A session reads most of the kit's skills before it acts, and they grew from
51,000 to 88,000 words in 18 days. This test keeps a table of the paths a
session takes and the files each reads in full, and a ceiling for each path:
its count, in words as `str.split()` counts them, on the day the ceiling was
last set.

- A path above its ceiling fails `test_no_path_is_above_its_ceiling`: cut
  words on that path, or move text to a file only the step that needs it reads.
- A ceiling more than 2% above its path's count fails
  `test_no_ceiling_is_more_than_2_percent_above_its_count`, so a cut is banked
  by lowering the ceiling in the same pull request: the ceilings only go down.
- Raising a ceiling is a change to this file, so a reviewer sees it, and the
  pull request that raises one says why in its body (`CONTRIBUTING.md`'s
  writing rules).

The files are the kit's source (`docs/`, `skills/`, `agents/`, `templates/`),
which projects receive. The skills the kit doesn't write (Matt Pocock's, which
the paths load) are counted at their vendored paths under `.claude/skills/`:
their count moves only with the kit's update pull request. A project's own
files (its profile and its rule documents) aren't the kit's words, and are
left out.
"""

import re
import shutil
from pathlib import Path

import pytest

from changelog_notes import entry, since_0110

ROOT = Path(__file__).resolve().parents[1]

FLOW = "docs/flow.md"

# The paths a session takes, and the files each reads in full, checked against
# what the skills tell a session to read:
# - a quick ticket: `start` step 4's "Quick ticket", whose end check is
#   `planning-checker`'s;
# - a spec: `start` step 4's "Spec": the interview loads `grilling` and
#   `domain-modeling` (all `grill-with-docs` does), then `to-spec` and
#   `to-tickets` are read, `planning-checker` makes the checks and
#   `review-panel` §8 the planning review, which starts the Correctness
#   reviewer;
# - building a ticket: `build-ticket`, which builds with `tdd` and reviews with
#   `review-panel`, which loads `code-review` and starts the Correctness
#   reviewer, the explorer and the fixer;
# - a run: `conductor`, whose "Read first" names the charter and
#   `enforcement.md`, which fills the ticket session's briefing, the tracking
#   issue and the by-hand issue from their templates, and ends with
#   `run-report`.
PATHS = {
    "a quick ticket": (
        FLOW,
        "skills/start/SKILL.md",
        "agents/planning-checker.md",
    ),
    "a spec": (
        FLOW,
        "skills/start/SKILL.md",
        "agents/planning-checker.md",
        "skills/review-panel/SKILL.md",
        "agents/correctness-reviewer.md",
        ".claude/skills/grilling/SKILL.md",
        ".claude/skills/domain-modeling/SKILL.md",
        ".claude/skills/to-spec/SKILL.md",
        ".claude/skills/to-tickets/SKILL.md",
    ),
    "building a ticket": (
        FLOW,
        "skills/build-ticket/SKILL.md",
        "skills/review-panel/SKILL.md",
        ".claude/skills/tdd/SKILL.md",
        ".claude/skills/code-review/SKILL.md",
        "agents/correctness-reviewer.md",
        "agents/ui-explorer.md",
        "agents/fixer.md",
    ),
    "a run": (
        FLOW,
        "skills/conductor/SKILL.md",
        "docs/charter.md",
        "docs/enforcement.md",
        "templates/ticket-session-prompt.md",
        "templates/tracking-issue.md",
        "templates/by-hand-issue.md",
        "skills/run-report/SKILL.md",
    ),
}

# Each path's ceiling, in words. Lower one when a cut is made (within 2% of
# its count); raise one only with the reason in the pull request's body.
CEILINGS = {
    "a quick ticket": 24_904,
    "a spec": 40_499,
    "building a ticket": 35_707,
    "a run": 51_377,
}

# How far above its path's count a ceiling may sit, as a percentage.
SLACK_PERCENT = 2


def count(root: Path, files) -> int:
    """The words in the files, as `str.split()` counts them."""
    return sum(len((root / f).read_text(encoding="utf-8").split()) for f in files)


def missing(root: Path, files) -> list[str]:
    """The files that aren't there, in the table's order."""
    return [f for f in files if not (root / f).is_file()]


def _missing_line(path: str, absent) -> str:
    return (
        f"{path}: {', '.join(absent)} not found. Correct the path's files in "
        f"tests/test_words_read.py to what the skills tell a session to read."
    )


def over_ceiling(root: Path, paths=PATHS, ceilings=CEILINGS) -> list[str]:
    """One line for each path above its ceiling, or with a file missing."""
    problems = []
    for path, files in paths.items():
        absent = missing(root, files)
        if absent:
            problems.append(_missing_line(path, absent))
            continue
        words, ceiling = count(root, files), ceilings[path]
        if words > ceiling:
            problems.append(
                f"{path}: {words:,} words, above its ceiling of {ceiling:,}. "
                f"Its files: {', '.join(files)}. Cut words on this path, or move "
                f"text to a file only the step that needs it reads. Raising the "
                f"ceiling is a change to tests/test_words_read.py, and its pull "
                f"request says why (CONTRIBUTING.md)."
            )
    return problems


def too_loose(root: Path, paths=PATHS, ceilings=CEILINGS) -> list[str]:
    """One line for each ceiling more than 2% above its path's count, or with a
    file missing."""
    problems = []
    for path, files in paths.items():
        absent = missing(root, files)
        if absent:
            problems.append(_missing_line(path, absent))
            continue
        words, ceiling = count(root, files), ceilings[path]
        if ceiling * 100 > words * (100 + SLACK_PERCENT):
            problems.append(
                f"{path}: its ceiling of {ceiling:,} is more than "
                f"{SLACK_PERCENT}% above its count of {words:,}. Lower it to "
                f"{words:,} in this pull request, so the cut is banked."
            )
    return problems


def _copy(tmp_path: Path) -> Path:
    """A temporary copy of the files the table names."""
    kit = tmp_path / "kit"
    for f in {f for files in PATHS.values() for f in files}:
        (kit / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / f, kit / f)
    return kit


# The kit as it is.


def test_every_path_has_a_ceiling():
    assert set(CEILINGS) == set(PATHS)


def test_every_file_on_a_path_exists():
    absent = {path: missing(ROOT, files) for path, files in PATHS.items()}
    assert not any(absent.values()), absent


def test_no_path_is_above_its_ceiling():
    problems = over_ceiling(ROOT)
    assert not problems, "\n".join(problems)


def test_no_ceiling_is_more_than_2_percent_above_its_count():
    problems = too_loose(ROOT)
    assert not problems, "\n".join(problems)


# The checks themselves, on a temporary copy of the kit.


@pytest.mark.parametrize("path", PATHS)
def test_100_words_more_on_a_path_fail_it(tmp_path, path):
    kit = _copy(tmp_path)
    ceilings = {p: count(kit, files) for p, files in PATHS.items()}
    assert over_ceiling(kit, ceilings=ceilings) == []
    last = kit / PATHS[path][-1]
    last.write_text(last.read_text(encoding="utf-8") + " word" * 100, encoding="utf-8")

    problems = over_ceiling(kit, ceilings=ceilings)

    line = next(p for p in problems if p.startswith(f"{path}:"))
    assert f"{ceilings[path] + 100:,} words, above its ceiling of {ceilings[path]:,}" in line
    for f in PATHS[path]:
        assert f in line
    assert "Cut words on this path, or move text to a file only the step that needs it reads" in line


@pytest.mark.parametrize("path", PATHS)
def test_a_ceiling_3_percent_above_its_count_fails(tmp_path, path):
    kit = _copy(tmp_path)
    ceilings = {p: count(kit, files) for p, files in PATHS.items()}
    assert too_loose(kit, ceilings=ceilings) == []
    ceilings[path] = ceilings[path] * 103 // 100

    problems = too_loose(kit, ceilings=ceilings)

    assert len(problems) == 1
    assert problems[0].startswith(f"{path}: its ceiling of {ceilings[path]:,} is more than 2% above")


def test_a_ceiling_2_percent_above_its_count_passes(tmp_path):
    kit = _copy(tmp_path)
    ceilings = {p: count(kit, files) * 102 // 100 for p, files in PATHS.items()}
    assert too_loose(kit, ceilings=ceilings) == []
    assert over_ceiling(kit, ceilings=ceilings) == []


@pytest.mark.parametrize("path", PATHS)
def test_a_missing_file_fails_both_checks(tmp_path, path):
    kit = _copy(tmp_path)
    gone = PATHS[path][-1]
    (kit / gone).unlink()
    ceilings = {p: 10**9 for p in PATHS}

    for check in (over_ceiling, too_loose):
        problems = check(kit, ceilings=ceilings)
        assert any(p.startswith(f"{path}: {gone} not found") for p in problems), problems


def test_words_are_counted_as_split_counts_them(tmp_path):
    (tmp_path / "a.md").write_text("One  line,\n\ttwo `words` here.\n", encoding="utf-8")
    assert count(tmp_path, ["a.md"]) == 5


def test_the_spec_path_has_the_agents_the_planning_review_starts():
    text = (ROOT / "skills/review-panel/SKILL.md").read_text(encoding="utf-8")
    start = text.index("\n## 8. The planning review")
    review = text[start:text.index("\n## ", start + 1)]
    agents = re.findall(r"`([a-z-]+)` agent\b", review)
    assert agents
    for agent in agents:
        assert f"agents/{agent}.md" in PATHS["a spec"], agent


# Its docs.


def test_contributing_names_the_test_in_its_writing_rules():
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    start = text.index("**Writing.**")
    writing = text[start:text.index("\n## ", start)]
    assert "tests/test_words_read.py" in writing
    assert "says why in its body" in writing


def _note(log: str | None = None) -> str:
    """#902's note, found before and after a release moves it under its version."""
    return entry("#902", since_0110(log))


def test_changelog_note_under_unreleased():
    note = _note()
    assert "(#902)." in note
    assert "tests/test_words_read.py" in note


def test_the_changelog_note_is_found_after_a_release_moves_it():
    # A release puts its version heading under "## Unreleased" and the notes under it.
    log = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    log = log.replace("## Unreleased\n", "## Unreleased\n\n## 0.9.9\n", 1)
    note = _note(log)
    assert "(#902)." in note
    assert "tests/test_words_read.py" in note
