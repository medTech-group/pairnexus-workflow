"""#999 (spec #956, "The batch"; split out of #964's pull request #997): a spec
draft's findings waiting for the batch survive a session that stops, and are
asked once, read as text contracts (seam 1).

Round 1 of #997 found a session that stops before the batch losing its waiting
findings, since only the handover listed them; round 2 found the fix for that
asking again a finding a posted batch had already asked (a spec under its safety
rules gets its batch before the next round; any spec's session can stop after
posting its batch and before publishing). Each finding waiting for the batch is
now listed below its round's result line on GitHub, numbered, and the batch's
post names the waiting finding each question asks: a session that carries on
asks each listed finding no posted question round names, and never one a posted
question round names. As the other planning text tests do, each test reads its
part with `tests/kit_text.py`'s shared readers."""

import re

from changelog_notes import entry
from kit_text import _planning_para as _para
from kit_text import _sentence, _sentences, _spec_path

COUNT = "The count across sessions."
ID = "round <n>, finding <k>"


def _count_sentence(words: str) -> str:
    return _sentence(_para(COUNT), words)


def _carrying_on() -> str:
    """§8 **The count across sessions**' one sentence on what a session that
    carries on asks in its batch."""
    return _count_sentence("no posted question round names")


# --- where the waiting findings are kept ------------------------------------------------


def test_a_draft_s_result_lists_each_finding_waiting_for_the_batch_below_its_line():
    s = _count_sentence("below its line")
    assert "result" in s and "waits for the batch" in s and "**Fixes**" in s, s
    # Each one numbered, so the batch can name it, with what the batch asks.
    assert f"`Waiting: {ID}`" in s, s
    for part in ("its kind", "the lines it quotes", "its question"):
        assert part in s, (part, s)
    # The session's own questions are decided before the result is posted, so none is missed.
    assert "the session adds" in s and "before posting" in s, s


def test_the_waiting_list_leaves_sensitive_data_out_and_marks_it():
    s = _count_sentence("below its line")
    assert "`profile.md`" in s and "left out and marked as left out" in s, s


def test_the_result_line_ends_as_it_would_without_the_waiting_list():
    # Round 2 of #997, note 10: a line listing them couldn't end with the new-rule suffix.
    s = _count_sentence("below its line")
    assert "the result line ends as it would without them" in s, s
    assert ", the one round under the new rule" in _para(COUNT)


def test_answers_md_never_takes_these_lines_named_as_lines():
    # Round 2 of #997, note 6: "them" read as the waiting findings once a sentence about them came first.
    s = _count_sentence("`answers.md` never takes")
    assert s == "`answers.md` never takes these lines.", s
    i = _sentences(_para(COUNT)).index(s)
    assert "in place of `started`" in _sentences(_para(COUNT))[i - 1]


def test_the_batch_s_post_names_the_waiting_finding_each_question_asks():
    s = _count_sentence("The batch's post names")
    assert "beside each question" in s and f"`{ID}`" in s, s


# --- a session that stops before the batch ------------------------------------------------


def test_a_session_that_carries_on_asks_each_listed_finding_no_posted_batch_asked():
    s = _carrying_on()
    assert re.search(r"asks,? in its batch,? each waiting finding no posted question round names", s), s
    assert "a session that stops before the batch loses none" in s, s


def test_an_ordinary_spec_s_carried_on_findings_are_asked_before_publishing():
    s = _carrying_on()
    assert "after its last round, before publishing" in s, s


def test_a_safety_spec_s_carried_on_findings_are_asked_before_its_next_round():
    s = _carrying_on()
    assert re.search(r"under its safety rules[^.;]*before its next round", s), s


# --- a session that stops after posting the batch and before publishing -------------------


def test_a_session_that_carries_on_never_asks_again_a_finding_a_posted_batch_named():
    # Round 2 of #997, finding 5: the session that carried on asked it a second time.
    s = _carrying_on()
    assert "never asks again one a posted question round names" in s, s
    assert "asked once" in s, s
    # Left open or unanswered there, it is an open finding, not a question for later.
    assert "left open or unanswered it is an open finding" in s and "**Open findings**" in s, s


def test_the_same_holds_for_a_safety_spec_whose_batch_came_before_its_next_round():
    # Its batch is posted between rounds, so a later round's result line can sit
    # after it: only a name in a posted question round marks a finding as asked.
    s = _carrying_on()
    assert "under its safety rules" in s, s
    assert "no posted question round names" in s and "never asks again" in s, s


# --- the count is still found ----------------------------------------------------------------


def test_a_posted_batch_shows_no_round_that_no_line_names():
    s = _count_sentence("The batch's post names")
    assert "so it shows no round a line doesn't name" in s, s


def test_the_count_not_found_example_leaves_the_batch_out():
    s = _count_sentence("a round ran that no line names")
    assert s.startswith("**When it can't find the count**"), s
    assert "such as a question round a planning round's fix raised, other than a batch" in s, s


# --- a safety rule first named ----------------------------------------------------------------


def test_once_a_rule_is_first_named_the_findings_still_waiting_join_the_batch_before_the_next_round():
    # Round 2 of #997, note 12: they stayed waiting though the next round needs the answers.
    s = _sentence(_para("Fixes:"), "with each round that raises one")
    assert re.search(r"once a rule is first named, the findings still waiting join the batch before the next round", s), s


# --- Fixes and start's Spec step 2 agree --------------------------------------------------------


def test_fixes_keeps_waiting_findings_below_a_draft_s_result_line():
    s = _sentence(_para("Fixes:"), "waiting for the owner")
    assert "result line" in s and "**The count across sessions**" in s, s
    assert "a session that stops before the batch loses none" in s, s


def test_fixes_post_names_the_waiting_finding_each_batch_question_asks():
    # Round 1 of #999, finding 10: a batch posted as Fixes says named no finding, so a session that carried on asked it again.
    s = _sentence(_para("Fixes:"), "Each question round is posted")
    assert "in the batch" in s and "beside" in s and f"`{ID}` it asks" in s, s


def test_start_s_step_2_posts_the_batch_naming_the_waiting_finding_each_question_asks():
    s = _sentence(_spec_path(), "kept for **the batch**")
    assert "beside each question" in s and f"`{ID}` it asks" in s, s


def test_start_s_step_2_carries_on_with_the_listed_findings_asked_once():
    s = _sentence(_spec_path(), "anything still open after the last round")
    assert "result line" in s and "**The count across sessions**" in s, s
    assert "no posted question round names" in s and "never one it names" in s, s


def test_start_s_step_2_sends_the_findings_still_waiting_with_a_rule_first_named():
    s = _sentence(_spec_path(), "A fix that would change what a decision means")
    assert re.search(r"once a rule is first named, with the findings still waiting", s), s


# --- the changelog -------------------------------------------------------------------------------


def test_changelog_note_under_unreleased():
    note = entry("#999")
    assert "batch" in note
    assert "tests/test_batch_across_sessions.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
