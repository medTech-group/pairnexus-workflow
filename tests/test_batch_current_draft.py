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
rules (its batch before the next round), and reads each batch question against
it. Dropping or rewording a waiting finding the current draft no longer contains
went to #1004, and the checker's mark for such a question about the owner's own
words to #1005. As the other planning text tests do, each test reads its part
with `tests/kit_text.py`'s shared readers."""

import re

from changelog_notes import entry
from kit_text import _bullet, _checker_section, _flatten, _lead, _sentence, _spec_path, _start_questions
from kit_text import _planning_para as _para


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


# --- the checker reads each batch question against the current draft ------------------------------


def test_the_checker_reads_each_batch_question_against_the_current_draft():
    s = _sentence(_checker_before_a_round(), "against the current draft")
    assert "each question" in s and "batch" in s, s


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
