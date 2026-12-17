"""#969: quick tickets ask only what is the owner's (spec #956, "Quick tickets";
answer 5), read as a text contract on `start`'s Quick ticket step 1 and §5
"Sorting new issues", through `tests/kit_text.py`'s shared readers: each test
reads one part and checks what it requires, not its wording, so a later
rewording that keeps the rule passes (seam 1).

The end check's **ask** findings narrow to the three kinds, asked in one batch
above **Publish it** with no check before it, the breakdown's batch's shape
(#967), which step 1 names rather than restates; the rest go under the ticket's
`## Decided for you`; its one re-read stays as its one last read, asking
nothing. §5's sorting, which uses the quick ticket's check, follows it."""

import re

from changelog_notes import entry, released
from conftest import KIT
from kit_text import (
    _bullet,
    _in_order,
    _quick_ticket_step_1,
    _read,
    _sentence,
    _sorting,
    _start_questions,
    _flatten,
)


def _ask() -> str:
    return _bullet(_quick_ticket_step_1(), "Its ask findings")


def _last_read() -> str:
    return _bullet(_quick_ticket_step_1(), "One re-read in all")


# --- Quick ticket step 1: the batch of the three kinds ---------------------------------


def test_only_the_three_kinds_of_ask_finding_are_asked_and_they_are_its_batch():
    s = _sentence(_ask(), "three kinds")
    # The three kinds as "Decision questions" defines them, and they make the batch.
    assert '"Decision questions"' in s and "batch" in s, s


def test_the_batch_is_named_as_the_breakdown_s_rather_than_restated():
    s = _sentence(_ask(), "three kinds")
    # Named: the breakdown's batch, where its shape is written (Spec step 3).
    assert "breakdown's" in s and '"Spec", step 3' in s, s
    # Not restated: the breakdown's own wording of the shape isn't copied here.
    a = _ask()
    for copied in ("the third when it can't be told", "never take from them"):
        assert copied not in a, copied


def test_every_other_ask_finding_is_decided_under_decided_for_you():
    s = _sentence(_ask(), "every other")
    assert re.search(r"\byou decide every other\b", s, re.I) and "`## Decided for you`" in s, s


def test_the_batch_is_asked_above_publish_it_with_no_check_before_it():
    s = _sentence(_ask(), "no check before it")
    assert "batch" in s and "before **Publish it**" in s and "**Leave them open**" in _ask(), s
    # Above Publish it: the batch's bullet comes before Publish it is asked.
    step = _quick_ticket_step_1()
    _in_order(step, "**Its ask findings**", "**One re-read in all,**", "**Publish it (Recommended)**")


def test_an_open_question_about_what_it_waits_for_waits_for_the_batch():
    d = _bullet(_quick_ticket_step_1(), "Decided for you:")
    s = _sentence(d, "open question")
    assert "its batch is answered or left open" in s, s
    assert "**ask** round" not in d


# --- Quick ticket step 1: the one last read, asking nothing -----------------------------


def test_the_one_re_read_is_its_one_last_read_and_asks_nothing():
    r = _last_read()
    s = _sentence(r, "since the end check")
    assert "last read" in s and re.search(r"\bask(s|ing) nothing\b", s), s
    # What it reads: what the batch's answers, any Change it and the fixes changed.
    assert "batch" in s and "**Change it**" in s and "fixes" in s, s
    # Its findings are never asked: fixes made, asks marked open in the section.
    assert "never asked" in _sentence(r, "**fix**")


def test_the_last_read_reads_the_decisions_taken_of_the_other_ask_findings():
    # Round 1 of #969, finding 1: a decision taken of an ask finding outside the batch is
    # one no read has seen, so the last read reads it (spec #956, "The reads": "the new
    # 'Decided for you' lines").
    s = _sentence(_last_read(), "since the end check")
    assert re.search(r"\bdecisions you made of its other \*\*ask\*\* findings\b", s), s


def test_the_last_read_runs_on_a_decision_taken_of_an_ask_finding_but_not_on_the_check_s_own_list():
    s = _sentence(_last_read(), "**Publish it** on a draft")
    # What still calls for no read: only the check's own list written into the section,
    # which the end check has read.
    assert re.search(r"\bbeyond writing the check's own list into `## Decided for you`", s), s
    # What now calls for it: anything else written there, a decision taken of an ask
    # finding among it, is a change the read is run for.
    assert "beyond writing its `## Decided for you`" not in s, s


# --- §5 Sorting new issues follows the same rule ----------------------------------------


def test_sorting_shows_the_batch_and_the_decisions_made_above_the_options():
    before = _sorting().split("- **Ready to build**", 1)[0]
    s = _sentence(before, "above the options")
    # The batch as step 1 makes it, and the other ask findings among the decisions shown.
    assert "batch" in s and "step 1" in s, s
    assert "**Decided for you**" in s and "**ask** findings outside the batch" in s, s


def test_ready_to_build_asks_only_the_batch_then_the_one_last_read():
    ready = _bullet(_sorting(), "Ready to build")
    s = _sentence(ready, "**Publish it**")
    assert re.search(r"\bask its batch now\b", s), s
    # Not every ask finding: only the batch.
    assert "ask its **ask** findings" not in ready
    assert "re-read as step 1 says" in s, s


def test_needs_more_information_asks_the_batch():
    s = _sentence(_sorting(), "among what the comment asks")
    assert "batch" in s and "**Needs more information**" in s, s
    assert "**ask** findings are among" not in s


# --- the other places that name the quick ticket's ask round -------------------------------


def test_start_s_decision_questions_names_the_quick_ticket_s_batch_among_a_check_s_own_rounds():
    s = _sentence(_flatten(_start_questions()), "own rounds get no check")
    assert "a quick ticket's batch" in s and "quick ticket's **ask** round" not in s, s


def test_no_source_names_a_quick_ticket_s_ask_round_any_more():
    for rel in ("skills/start/SKILL.md", "docs/flow.md", "skills/next/SKILL.md"):
        assert "quick ticket's **ask** round" not in _flatten(_read(rel)), rel


# --- changelog ---------------------------------------------------------------------------------


def test_the_changelog_notes_969_under_unreleased_with_version_unchanged():
    note = entry("#969")
    assert "Words read:" in note and "test_quick_ticket_batch.py" in note
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelog_note_gives_a_true_reason_planning_checker_is_unchanged():
    # Round 1 of #969, finding 2: `planning-checker` names the quick ticket's re-read
    # (its inputs, how it reads), so the note doesn't say it names none.
    checker = _flatten(_read("agents/planning-checker.md"))
    assert "A re-read of a quick ticket reads as that read does" in checker
    s = _sentence(_flatten(entry("#969")), "unchanged here")
    assert "name neither the quick ticket's re-read" not in s, s
    assert "`planning-checker`" in s and "re-read" in s and "hold as they are" in s, s


def test_the_tests_page_lists_the_quick_ticket_readers():
    page = _read("docs/architecture/tests.md")
    for name, words in (("_quick_ticket_step_1", "Quick ticket path, step 1"), ("_sorting", "§5, Sorting new issues")):
        line = re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*\(#969\)\.$", page, re.M)
        assert line and words in line[0] and "`test_quick_ticket_batch.py`" in line[0], name
