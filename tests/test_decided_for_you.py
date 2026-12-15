"""#963 (spec #956, ADR 0003 item 5): a spec's "Decided for you", the three
kinds, and the D-lines that settle the rest, read as text contracts (seam 1).

Once a draft exists, a question a planning round's fix raises reaches the owner
only when it is one of the three kinds: it would change the owner's own words,
it touches a safety rule, or it has no basis for a recommendation. The session
decides every other one and writes it as a numbered line in the spec's
`## Decided for you` section. As the other planning text tests do, each test
reads one part of a document (a section, a bold-led paragraph, a sentence) and
checks what it requires rather than its exact wording."""

import re

from changelog_notes import entry, released
from conftest import KIT
from kit_text import (
    START,
    _between,
    _entry,
    _flatten,
    _flow_questions,
    _flow_step,
    _lead,
    _planning,
    _read,
    _sentence,
)


def _start_questions() -> str:
    """`start`'s "Decision questions": from its bold lead to the next heading."""
    return _between(_read(START), "\n**Decision questions**", "\n## ")


def _both_briefs() -> str:
    return _flatten(_lead(_planning(), "Both briefs"))


# --- the three kinds, in the flow and in `start` ---------------------------------


def _assert_the_three_kinds(k: str):
    # The first kind: the owner's own words, their request among them, never an accepted recommendation.
    first = _sentence(k, "own words")
    assert "**the owner's own words**" in first
    assert "raised the work" in first
    assert re.search(r"never only (a|an) (accepted )?recommendation", first), first
    # The second: a safety rule. The third: no basis for a recommendation.
    assert "safety rule" in k
    assert "no basis for a recommendation" in k
    # Everything else is decided, as a "Decided for you" line.
    assert re.search(r'(decides|decide) every other one[^.]*"Decided for you"', k), k


def test_the_flow_s_decision_questions_define_the_three_kinds():
    k = _flatten(_lead(_flow_questions(), "The three kinds"))
    _assert_the_three_kinds(k)
    # Once a draft exists, and the request's places named (spec #956, the first kind).
    assert "Once a draft exists" in k
    for place in ("item's issue", "edit's request", "**Change it**"):
        assert place in k, place
    # Until item 6 ships, every question with no basis is the owner's (answer 1).
    assert "#954" in k


def test_start_s_decision_questions_define_the_three_kinds():
    k = _flatten(_lead(_start_questions(), "The three kinds"))
    _assert_the_three_kinds(k)
    assert 'flow, "Decision questions"' in k


def test_the_questions_fixes_sends_are_only_the_three_kinds():
    # Both intros list the questions a planning review's Fixes sends: now only the three kinds.
    for intro in (_flow_questions().split("\n\n", 1)[0], _start_questions().split("\n- ", 1)[0]):
        s = _sentence(intro, "**Fixes**")
        assert "three kinds" in s, s


# --- §8 Fixes, and the flow's §1 step 5 and §2 step 1 ------------------------------


def test_section_8_fixes_decides_a_question_that_isn_t_one_of_the_three_kinds():
    fixes = _flatten(_lead(_planning(), "Fixes:"))
    s = _sentence(fixes, "A fix that would change what a decision means")
    assert "only when" in s and "three kinds" in s
    decided = _sentence(fixes, "Any other")
    assert "decides" in decided and '"Decided for you" line' in decided
    # The session may add to the questions, and never takes from them (End check fix 7).
    s = _sentence(fixes, "add to")
    assert re.search(r"may add to [^.;]*never tak", s), s


def test_flow_1_step_5_and_2_step_1_say_the_same():
    # #992: read with the shared `_flow_step`, which ends a step at its own text.
    s = _sentence(_flow_step(1, 5), "A fix that would change what a decision means")
    assert "only when" in s and "three kinds" in s, s
    assert 'any other is a "Decided for you" line' in s, s
    s = _sentence(_flow_step(2, 1), "planning review as §1 step 5 does")
    assert "outside the three kinds" in s and "`## Decided for you`" in s, s


# --- the reviewers' briefs ------------------------------------------------------------


def test_both_briefs_mark_each_question_s_kind_the_third_when_they_can_t_tell():
    b = _both_briefs()
    s = _sentence(b, "whose fix would raise a question")
    assert "three kinds" in s and "session's to decide" in s
    assert re.search(r"the third (kind )?when [^.;]*can't tell", s), s


def test_the_both_briefs_paragraph_follows_the_two_reviewers():
    p = _planning()
    assert p.index("- **Spec:**") < p.index("\n**Both briefs") < p.index("No Standards reviewer")
    # Both reviewers are briefed with it.
    assert "both reviewers" in _flatten(_lead(p, "Both briefs")).lower()


def test_a_d_line_settles_the_answer_it_names_unless_the_owner_objected():
    s = _sentence(_both_briefs(), "settles that answer")
    assert "names the accepted recommendation it replaces" in s
    assert "as a listed fix does" in s
    assert re.search(r"unless the owner objected after it", s)
    assert re.search(r"never report[^.;]*dropped", s), s


def test_a_line_replacing_the_owner_s_own_words_settles_nothing_and_is_reported():
    s = _sentence(_both_briefs(), "settles nothing")
    assert "**the owner's own words**" in s
    assert "report it" in s


def _spec_brief() -> str:
    """§8's **Spec:** brief, read with the shared readers (#991)."""
    return _flatten(_lead(_planning(), "Spec:"))


def test_the_spec_brief_counts_a_d_line_among_what_settles_an_answer():
    s = _sentence(_spec_brief(), "settles which answer stands")
    assert '"Decided for you" line' in s


def test_a_d_line_settles_a_conflict_a_check_left_open():
    # #963 round 1's finding 12: a D-line settles the answer it names (**Both briefs**), a conflict
    # a check left open included, so the Spec brief doesn't report it as stated as settled.
    s = _sentence(_spec_brief(), "lists as left open")
    assert re.search(r'until [^:]*"Decided for you" line[^:]*: until then, report', s), s


def test_an_unclear_later_answer_goes_to_the_owner_only_when_of_the_three_kinds():
    # #963 round 1's finding 12: **Fixes** sends the owner only the three kinds; the session decides the rest.
    s = _sentence(_spec_brief(), "unclear whether they do")
    assert re.search(r"report it, so it goes to the owner when it is one of the three kinds \(\*\*Fixes\*\*\)", s), s


def test_a_later_round_doesn_t_report_an_answer_a_d_line_settles_as_dropped():
    later = _flatten(_lead(_planning(), "A later round's briefs"))
    s = _sentence(later, "drops or changes")
    assert '"Decided for you" line' in s and "settles" in s


# --- the spec's `## Decided for you` section ---------------------------------------


def _section() -> str:
    return _flatten(_lead(_planning(), "Decided for you."))


def test_the_section_is_last_in_the_spec_s_body_after_further_notes():
    s = _sentence(_section(), "after Further Notes")
    assert "`## Decided for you`" in s and "last" in s and "after Further Notes" in s


def test_each_line_is_numbered_in_the_form_745_reads_on_from_the_last_d_number():
    d = _section()
    assert "`- **Dn.** …`" in d
    s = _sentence(d, "numbered on from")
    assert "last D-number used anywhere for the spec" in s
    for place in ("its tickets' `## Decided for you`", '"Breakdown to publish"', "earlier edits"):
        assert place in s, place


def test_each_line_gives_what_it_rests_on_gives_up_and_would_make_it_wrong():
    d = _section()
    for part in ("rests on", "gives up", "make it wrong"):
        assert part in d, part


def test_a_line_replacing_an_accepted_recommendation_names_it_and_stands_unless_objected():
    s = _sentence(_section(), '"replaces answer 4"')
    assert "accepted" in s and "stands unless the owner objects" in s


def test_a_pull_request_s_d_lines_go_in_its_body():
    assert "its body" in _sentence(_section(), "for a pull request")


# --- §8 The inputs ----------------------------------------------------------------------


def _inputs() -> str:
    return _lead(_planning(), "The inputs,")


def test_each_round_s_spec_md_holds_the_section():
    bullet = _flatten([b for b in _inputs().split("\n- ") if "as `spec.md`" in b][0])
    assert "`## Decided for you`" in bullet


def test_answers_md_takes_d_lines_kept_elsewhere_and_the_request_tagged():
    bullet = _flatten([b for b in _inputs().split("\n- ") if "as `answers.md`" in b][0])
    s = _sentence(bullet, '"Decided for you" lines')
    for place in ("planning pull request's body", '"Breakdown to publish" post', "earlier edit"):
        assert place in s, place
    assert "raised the work" in s and "**the owner's own words**" in s


# --- sensitive data -----------------------------------------------------------------------


def test_sensitive_data_is_left_out_of_the_section_and_marked():
    s = _sentence(_section(), "Sensitive data")
    assert "`profile.md`" in s and "left out" in s and "marked as left out" in s


def test_sensitive_data_is_left_out_of_the_open_findings_comment_and_marked():
    s = _sentence(_flatten(_lead(_planning(), "Open findings.")), "Sensitive data")
    assert "`profile.md`" in s and "marked as left out" in s


# --- the glossary ---------------------------------------------------------------------------


def test_the_glossary_says_what_decided_for_you_is():
    what = _flatten(_entry("Decided for you").split("**Why it matters to you:**", 1)[0])
    # Round 1's finding 13: a quick ticket keeps its own, so the entry names a ticket beside a spec.
    assert "[spec](#spec) or [ticket](#ticket)" in what, what
    assert len(_read("docs/glossary.md")) < 6500


# --- the changelog --------------------------------------------------------------------------


def test_changelog_note_under_unreleased():
    note = entry("#963")
    assert "Decided for you" in note
    assert "tests/test_decided_for_you.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path


def test_the_glossary_bullet_lists_every_entry_the_change_shortened():
    # Round 2's finding 3: each entry this change shortened is named among those "shorter".
    bullet = _lead(entry("#963"), "Glossary:")
    shorter = re.search(r", and (\*\*Profile\*\*.*) are shorter", bullet)
    assert shorter, bullet
    for name in ("Profile", "Solo mode", "Protect `main`", "Commit", "Cloud session", "Ticket"):
        assert f"**{name}**" in shorter.group(1), name


def test_changelog_note_for_the_spec_brief_tests_under_unreleased():
    # #991: the tests split out of #963's pull request, with their note.
    note = entry("#991")
    assert "Spec brief" in note and "`_lead`" in note
    assert "tests/test_decided_for_you.py" in note
    assert "`VERSION` is unchanged" in note


def test_changelog_note_for_the_flow_step_reader_under_unreleased():
    # #992: the reader and its test split out of #963's pull request, with their note.
    note = entry("#992")
    assert "`_flow_step`" in note and "`docs/architecture/tests.md`" in note
    assert "`flow §<section> has no step <n>`" in note
    assert "tests/test_decided_for_you.py" in note and "tests/test_kit_text.py" in note
    assert "`VERSION` is unchanged" in note
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_spec_brief_note_says_only_what_test_kit_text_checks():
    # Round 1's finding 3: the guard in tests/test_kit_text.py checks that the Spec brief is
    # read with `_lead` and that `_planning()` is never split by hand; it doesn't check every
    # cut of §8 (the inputs' bullets above are split by hand), so the note claims no more.
    s = _sentence(entry("#991"), "`tests/test_kit_text.py` checks")
    assert "`_lead`" in s and "`_planning()`" in s, s
    assert "nowhere" not in s, s
