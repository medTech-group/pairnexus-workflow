"""#900: a build review marks a ticket for a defect outside the change only
above a floor (ADR 0003, item 7), read as a text contract on `review-panel`
§10, the rule every build reviewer is given, and the Correctness reviewer's
file, by bold lead and key phrase as `tests/test_planning_six_kinds.py` reads
§8: each test checks what a part says, not its exact wording."""

import re
import subprocess
import sys

from changelog_notes import entry
from conftest import KIT
from test_planning_six_kinds import PANEL, REVIEWER, _between, _flatten, _lead, _read
from workflow import handoff, reviews

# The definition of the project's safety rules, as §8 and the reviewer's
# file give it (#896): §10 says it in the same words.
SAFETY_RULES = (
    "The project's safety rules are the rules its rule documents (`project.rules`, copied into `rules.md`) "
    "list under a heading that names safety, security or what must not break "
    '("Safety rules", "Security", "Must not break"), and `profile.md`\'s sensitive-data and secrets sections. '
    "They need not be about safety in the narrow sense: a rule about money, stored data, a public interface, "
    "approved wording or a legal duty is one when the project lists it there. "
    "A rule listed elsewhere is not one, however firmly it is written, and a project that lists none has none."
)
# The floor's three kinds, by words only each uses.
FLOOR = {
    "security or safety": r"a security or safety problem \(a breach of one of the project's safety rules is one\)",
    "data": r"with a reproducer, lost or exposed data",
    "test": r"with a reproducer, a broken or flaky test, or a required check that fails",
}


def _rule() -> str:
    """`review-panel` §10, the last section, as written."""
    return _read(PANEL).split("\n## 10. The rule for build reviewers\n", 1)[1]


def _marks() -> str:
    return _lead(_rule(), "Marks")


def _floor() -> str:
    return _lead(_rule(), "The floor")


def _ticket_mark() -> str:
    found = [b for b in re.split(r"\n- ", _marks()) if b.startswith("**a ticket to fix it**")]
    assert len(found) == 1, "one **a ticket to fix it** mark"
    return _flatten(found[0])


# --- the floor ----------------------------------------------------------------


def test_the_floor_gives_its_three_kinds_each_once():
    text = _flatten(_floor())
    items = re.findall(r"^\s*- (.+)$", _floor(), re.M)
    for kind, words in FLOOR.items():
        assert len(re.findall(words, text)) == 1, kind
    assert sum(1 for i in items if any(re.search(w, _flatten(i)) for w in FLOOR.values())) == 3, items


def test_the_floor_governs_findings_outside_the_change_and_the_reviewer_places_them():
    text = _flatten(_floor())
    assert "code the change neither touches nor reaches" in text
    assert re.search(r"a written rule( \([^)]*\))? broken outside the change's own lines", text)
    assert re.search(r"The reviewer places (each|the) finding against the floor, never the session", text)


def test_the_rest_is_a_note_with_known_true():
    text = _flatten(_floor())
    assert re.search(r"Anything else of that kind is marked \*\*note\*\*, with `known: true`", text)
    assert '"Known defects"' in text
    note = [b for b in re.split(r"\n- ", _marks()) if b.startswith("**note:**")]
    assert len(note) == 1 and "below the floor" in _flatten(note[0])


def test_the_ticket_mark_sends_outside_findings_through_the_floor_and_keeps_late_and_reuse():
    mark = _ticket_mark()
    assert "above the floor" in mark
    assert "a copy of existing logic the reuse rule lets through" in mark
    assert "on lines already reviewed, that isn't one of the kinds that still block" in mark


def test_each_ticket_names_its_floor_in_the_report_with_the_six_values():
    report = _flatten(_lead(_rule(), "How to report"))
    assert re.search(r"\*\*Floor:\*\* for a finding marked ticket, `security`, `safety`, `data` or `test`, or `reuse` or `late`", report)
    assert re.search(r"\*\*Known:\*\* yes for a note below the floor", report)


def test_a_data_or_test_ticket_gives_a_reproducer_in_the_report_and_under_reproducers():
    # The findings file refuses a `data` or `test` ticket with no reproducer,
    # so the reviewer is told to give one where it reads what to report.
    report = _flatten(_lead(_rule(), "How to report"))
    line = re.search(r"\*\*Reproducer:\*\* ([^;]*);", report).group(1)
    assert "blocks" in line and re.search(r"ticket with the floor `data` or `test`", line), line
    reproducers = _flatten(_lead(_rule(), "Reproducers")).split(":", 1)[0]
    assert "marked blocks" in reproducers and re.search(r"ticket with the floor `data` or `test`", reproducers), reproducers


# --- a security problem the change adds, marked a ticket (#923) ---------------


def _exception() -> str:
    """§3's paragraph on the findings file, from its one exception on."""
    section = _flatten(_between(_read(PANEL), "\n## 3. After each round\n", "\n## 4."))
    start = "The one exception is a security problem the change adds (`security: change`) marked a ticket to fix it"
    assert section.count(start) == 1, "one exception in §3"
    return start + section.split(start, 1)[1].split(" A note is answered", 1)[0]


SECURITY_CHANGE_FLOOR = r"floor `security`"


def test_section_3s_exception_and_the_floor_name_the_same_floor_for_a_security_change_ticket():
    exception = _exception()
    floor = _flatten(_floor())
    assert re.search(r"[Aa] security problem the change adds (\(`security: change`\) )?marked a ticket to fix it", floor), floor
    floor_sentence = [s for s in re.split(r"(?<=\.) ", floor) if "security problem the change adds" in s]
    for joined in (exception, " ".join(floor_sentence)):
        assert re.search(SECURITY_CHANGE_FLOOR, joined), joined
        assert "fixed in the pull request" in joined, joined
        assert "no `issue`" in joined, joined
        assert "not clean" in joined, joined
    # The floor names no other floor for it.
    for other in ("safety", "data", "test", "reuse", "late"):
        assert not re.search(rf"security: change`[^.]*floor `{other}`", floor), other


def test_section_4s_findings_file_says_which_security_goes_with_which_floor():
    four = _flatten(_between(_read(PANEL), "\n## 4. Post the review record\n", "\n## 5."))
    assert re.search(r"`security` needs `security: main` or `security: change`", four), four
    assert re.search(r"`safety` needs `security: main`", four), four


def test_the_merge_rule_says_a_security_change_ticket_keeps_a_review_unclean():
    flow = _flatten((KIT / "docs/flow.md").read_text(encoding="utf-8"))
    assert "a security problem the change adds marked a ticket to fix it is one too" in flow


def test_a_security_change_ticket_gives_a_reproducer_in_the_report_under_reproducers_and_in_section_4():
    # The findings file refuses a `security: change` ticket with no
    # reproducer, as it refuses `blocks` without one: it blocks too.
    report = _flatten(_lead(_rule(), "How to report"))
    line = re.search(r"\*\*Reproducer:\*\* ([^;]*);", report).group(1)
    assert "blocks" in line and "security problem the change adds" in line, line
    reproducers = _flatten(_lead(_rule(), "Reproducers")).split(":", 1)[0]
    assert "marked blocks" in reproducers and "security problem the change adds" in reproducers, reproducers
    four = _flatten(_between(_read(PANEL), "\n## 4. Post the review record\n", "\n## 5."))
    keys = four.split("Each finding (section 3) gives", 1)[1].split(" For example:", 1)[0]
    assert re.search(r"a `ticket` with `security: change` (has|needs) a `reproducer`", keys), keys


def _blocking_said(text: str) -> None:
    """A place that says which findings block names both kinds: marked
    `blocks`, and a security problem the change adds marked a ticket."""
    assert "blocks" in text, text
    assert re.search(r"security problem the change adds (\(`security: change`\) )?marked a ticket to fix it", text), text


def test_every_place_saying_which_findings_block_names_a_security_change_ticket():
    # §4's bullet on records written under the rule.
    four = _between(_read(PANEL), "\n## 4. Post the review record\n", "\n## 5.")
    _blocking_said(_flatten(_between(four, "- **Under the rule** (section 10)", "```")))
    # `workflow hand-off --help`, on --record.
    p = subprocess.run([sys.executable, "-B", str(KIT / "scripts/workflow.py"), "hand-off", "--help"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    _blocking_said(_flatten(p.stdout).rsplit("--record FILE", 1)[1].split("--tickets", 1)[0])  # past the usage line
    # The docstrings of the record's reader and the hand-off.
    _blocking_said(_between(_flatten(reviews.__doc__), "worked out from the findings' marks", "and the line names"))
    _blocking_said(_between(_flatten(handoff.__doc__), "The open blocking findings come from", "A record carries"))


# --- what doesn't change ------------------------------------------------------


def test_a_security_problem_on_the_base_branch_still_goes_the_adr_0001_way():
    text = _flatten(_floor())
    assert re.search(r"`security: main`, with its area", text)
    assert "with or without a reproducer" in text
    security = _flatten(_lead(_rule(), "Security"))
    assert "A security or safety problem in code already on the base branch: `security: main`, with its area." in security


def test_a_ticket_for_a_protected_path_is_still_an_owner_task():
    assert "a protected path is an owner task" in _flatten(_floor())


def test_what_blocks_is_unchanged():
    blocks = _lead(_rule(), "What blocks").split("\n\n", 1)[0]
    items = [_flatten(i) for i in re.findall(r"^- (.+)$", blocks, re.M)]
    assert items == [
        "a defect in the change's own lines;",
        "something the change breaks elsewhere (a regression in code it reaches);",
        "something the change makes reachable;",
        "an acceptance criterion not met;",
        "new behaviour without a test;",
        "a safety breach the change adds;",
        "a security problem the change adds;",
        "a breach of a written rule (`rules.md` or an architecture document given) in the change's own lines.",
    ]


# --- which rules are safety rules --------------------------------------------


def test_section_10_says_which_rules_are_the_projects_safety_rules_in_section_8s_words():
    assert _lead(_rule(), "The project's safety rules")
    assert SAFETY_RULES in _flatten(_rule()).replace("**", "")
    assert SAFETY_RULES in _flatten(_between(_read(PANEL), ". The planning review\n", "\n## ")).replace("**", "")


# --- the Correctness reviewer -------------------------------------------------


def test_the_correctness_reviewer_says_the_floor_in_the_same_words():
    reviewer = _flatten(_read(REVIEWER))
    floor = _flatten(_floor())
    for words in FLOOR.values():
        assert re.search(words, reviewer), words
    assert re.search(r"The reviewer places (each|the) finding against the floor, never the session", reviewer)
    assert re.search(r"Anything else of that kind is marked \*\*note\*\*, with `known: true`", reviewer)
    # The floor's list, word for word in both.
    items = re.findall(r"^\s*- (.+)$", _floor(), re.M)
    for item in items[:3]:
        assert _flatten(item) in reviewer, item
    assert floor


def test_the_changelog_notes_it():
    note = entry("#900")
    assert "floor" in note and "`known: true`" in note and "Known defects" in note
