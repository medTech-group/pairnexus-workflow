"""#1000 (spec #956, "The batch"; found by round 3 of #964's pull request #997):
the check before a spec's batch reads each question against the current draft,
read as text contracts (seam 1).

The case: round 1 sends finding A, about section X, to the batch; round 2's fix
for another finding rewrites section X. The batch is asked against the current
draft, but its check read only round 1's draft and the finding, and a later
round never reports A again (**A later round's briefs**), so nothing confirmed
A still applied, and an answer of **Leave them open** made it an open finding
holding tickets. Now the check also gets the current draft, with every fix made
so far: the draft as it will be published for an ordinary spec (its batch after
the last round), or as its next round will read it for a spec under its safety
rules (its batch before the next round). A waiting finding the current draft no
longer contains is dropped from the batch, or its question reworded to the
current text, before the batch is asked; the batch's post names each one dropped,
so a session that carries on (#999) never asks it again. As the other planning
text tests do, each test reads its part with `tests/kit_text.py`'s shared
readers."""

import re

from changelog_notes import entry
from kit_text import _bullet, _checker_section, _flatten, _lead, _sentence, _sentences, _spec_path, _start_questions
from kit_text import _planning_para as _para

ID = "round <n>, finding <k>"


def _inputs() -> str:
    """`start`'s "Before each round", its **Its inputs.** item, flattened."""
    return _flatten(_lead(_start_questions(), "Its inputs."))


def _checker_inputs() -> str:
    """`planning-checker`'s "Your inputs", flattened."""
    return _checker_section("Your inputs")


def _checker_before_a_round() -> str:
    """`planning-checker`'s **Before a round:** read, flattened."""
    return _bullet(_checker_section("The reads"), "Before a round:")


def _current_draft_defined(s: str) -> None:
    """The current draft is the draft with every fix made so far, which covers
    both kinds of spec: an ordinary spec's batch reads it as it will be
    published, a safety spec's as its next round will read it."""
    assert "the current draft" in s, s
    assert "every fix made so far" in s, s
    assert "as it will be published" in s, s
    assert re.search(r"under its safety rules[^.;]*as its next round will read it", s), s


# --- the check's inputs: the current draft as well as the round's ---------------------------------


def test_start_s_check_before_the_batch_gets_the_current_draft_as_well_as_the_round_s():
    s = _sentence(_inputs(), "For the batch")
    # The round's draft and the finding behind each question stay...
    assert "the draft or diff each question's round reviewed and the finding behind it" in s, s
    # ...and the current draft joins them (seam 1, criterion 1).
    _current_draft_defined(s)


def test_review_panel_s_check_before_the_batch_gets_the_current_draft_too():
    s = _sentence(_para("Before each question round"), "For a question a planning round's fix raises")
    assert "the draft or diff that round reviewed and the finding behind the question" in s, s
    # As `start`'s rule defines it, which this section's inputs follow.
    assert "for the batch the current draft, as `start`'s rule says" in s, s


def test_the_checker_s_inputs_name_the_current_draft_for_the_batch():
    s = _checker_inputs()
    assert "the draft or diff it reviewed and the finding behind it" in s, s
    assert re.search(r"for the batch,? also the current draft", s), s


def test_a_finding_an_earlier_session_left_has_its_waiting_line_for_its_draft():
    # Round 1 of #999, note 16: a carried-on finding's round draft went with
    # that session's /tmp, so its `Waiting:` line (the lines it quotes) stands for it.
    s = _sentence(_inputs(), "For the batch")
    assert "an earlier session left" in s and "`Waiting:` line" in s and "`/tmp`" in s, s


# --- what the check does with a question the current draft no longer fits --------------------------


def test_the_checker_reads_each_batch_question_against_the_current_draft():
    s = _sentence(_checker_before_a_round(), "against the current draft")
    assert "each question" in s and "batch" in s, s


def test_a_batch_question_the_current_draft_no_longer_fits_is_a_fix_dropped_or_reworded():
    # The case: round 2's fix rewrote the section round 1's finding quotes.
    s = _sentence(_checker_before_a_round(), "against the current draft")
    assert "no longer contains" in s and "rewritten or gone" in s, s
    assert "wrong fact" in s and "**fix**" in s, s
    # Both ways out.
    assert "drop the question" in s, s
    assert "reword it to the current text" in s and "the problem is still there" in s, s


def test_a_stale_batch_question_about_the_owner_s_own_words_is_still_a_fix():
    # Round 1 of #1003, finding 11: round 1's finding would change answer 7,
    # tagged the owner's own words, and round 2's fix rewrote the lines it quotes.
    # Dropping or rewording its question changes no answer, so it is a fix...
    s = _sentence(_checker_before_a_round(), "against the current draft")
    assert "a **fix** even when about the owner's own words, since it changes no answer" in s, s
    # ...while any other finding about their words is still always ask.
    rule = _sentence(_checker_section("Ask or fix"), "always **ask**")
    assert "A finding about an answer tagged as the owner's own words is always **ask**" in rule, rule


def test_fixes_drops_or_rewords_a_waiting_finding_before_the_batch_is_asked():
    s = _sentence(_para("Fixes:"), "no longer contains")
    assert "waiting finding" in s and "the current draft" in s, s
    # The case the ticket gives: a later round's fix rewrote the lines it quotes.
    assert "a later round's fix" in s, s
    assert "dropped from the batch" in s and "reworded to the current text" in s, s
    assert "before the batch is asked" in s, s


def test_only_the_check_drops_a_batch_question_and_one_that_fails_drops_none():
    # Round 1 of #1003, findings 6 and 9: the session never takes from the
    # questions, so a check that fails twice leaves each one asked as it stands.
    s = _sentence(_para("Fixes:"), "no longer contains")
    assert "only as its check says" in s, s
    assert "when the check fails, none is dropped" in s, s
    assert "unchecked" not in s and "as the session reads it" not in s, s
    assert "never takes from them" in _para("Fixes:")
    # Asked all the same, its post saying it wasn't checked.
    failed = _sentence(_para("Before each question round"), "If the read fails")
    assert "ask the question round all the same" in failed and "wasn't checked" in failed, failed


def test_fixes_drop_holds_for_an_ordinary_spec_and_one_under_its_safety_rules():
    # One rule for both: the ordinary spec's one batch after the last round and
    # the safety spec's batch before its next round both go through it.
    s = _sentence(_para("Fixes:"), "no longer contains")
    assert "every batch" in s, s
    i = _sentences(_para("Fixes:")).index(s)
    before = " ".join(_sentences(_para("Fixes:"))[:i])
    assert "after the last round and before the spec is published" in before
    assert "A spec under its safety rules gets its batch with each round that raises one" in before


# --- the batch's post names each one dropped, so it is never asked again ------------------------


def test_fixes_post_names_each_finding_the_batch_dropped():
    s = _sentence(_para("Fixes:"), "Each question round is posted")
    assert f"`{ID}` it asks" in s, s
    assert "each finding it dropped, with why" in s, s


def test_a_batch_left_with_no_question_is_posted_all_the_same():
    s = _sentence(_para("Fixes:"), "no question left")
    assert "posted all the same" in s and "dropped" in s, s


def test_the_count_names_the_dropped_ones_so_a_carried_on_session_never_asks_them():
    s = _sentence(_para("The count across sessions."), "The batch's post names")
    assert "beside each question" in s and f"`{ID}` it asks" in s, s
    assert "each one it dropped" in s, s
    assert "so it shows no round a line doesn't name" in s, s
    # #999's rule then counts a dropped one as named: never asked again.
    carry = _sentence(_para("The count across sessions."), "no posted question round names")
    assert "never asks again one a posted question round names" in carry, carry


def test_a_finding_the_batch_dropped_was_never_asked_and_is_not_open():
    # Round 1 of #1003, finding 10: a later session reads a dropped one as never
    # asked, not as unanswered, so it holds no ticket...
    carry = _sentence(_para("The count across sessions."), "no posted question round names")
    assert "left open or unanswered it is an open finding" in carry, carry
    assert "one the batch's post names as dropped was never asked and is not open" in carry, carry
    # ...and **Open findings** says the same, beside the questions that are.
    s = _sentence(_para("Open findings."), "batch question left open or unanswered")
    assert "is an open finding too" in s, s
    assert "one the batch's post names as dropped is not" in s, s


def test_a_later_round_still_never_reports_a_waiting_finding_and_says_the_check_reads_it():
    s = _sentence(_para("A later round"), "waiting for the owner")
    assert "never report it again" in s, s
    assert "the batch's check reads it against the current draft" in s, s


# --- start's Spec step 2 agrees ---------------------------------------------------------------------


def test_start_s_step_2_checks_the_batch_against_the_current_draft_too():
    s = _sentence(_spec_path(), "kept for **the batch**")
    assert "checked before it's asked, against the current draft too" in s, s


# --- the changelog -----------------------------------------------------------------------------------


def test_changelog_note_under_unreleased():
    note = entry("#1000")
    assert "current draft" in note
    assert "tests/test_batch_current_draft.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
