"""#1004 (spec #956, "The batch"; split out of #1000's pull request #1003): a
finding the batch dropped is never asked again and is no open finding, read as
text contracts (seam 1).

The case: round 1 sends finding A, about section X, to the batch; round 2's fix
for another finding rewrites section X. The batch's check reads A against the
current draft (#1000) and finds the draft no longer contains it, so A is dropped
from the batch, or, where the problem is still there, its question reworded to
the current text, before the batch is asked. Only the check drops or rewords a
question: a check that fails drops none, since the session may add to the
questions and never takes from them (round 1 of #1003, findings 6 and 9). The
batch's post names each finding it dropped, with why. A session that carries on
after the batch was posted reads that post under #999's rule ("never asks again
one a posted question round names: asked once, left open or unanswered it is an
open finding"): round 1 of #1003 (finding 10) found it reading a dropped one as
named and unanswered, an open finding that, touching no criterion, holds all
the spec's tickets, and round 2 (finding 6) found `start`'s Spec steps 2 and 3
still counting it after `review-panel` §8 stopped. So every place that decides
whether a batch finding is open says a dropped one is not, and each is read
here, for an ordinary spec (its batch after the last round) and one under its
safety rules (its batch before the next round). As the other planning text
tests do, each test reads its part with `tests/kit_text.py`'s shared readers."""

import pytest

from changelog_notes import entry
from kit_text import ID, _bullet, _carrying_on, _checker_before_a_round, _checker_section, _flatten, _flow_questions
from kit_text import _lead, _sentence, _sentences, _spec_path, _spec_step_3, _start_questions
from kit_text import _planning_para as _para

DROPPED = "each finding it dropped, with why"
NOT_OPEN = "one the batch's post names as dropped"


def _drop() -> str:
    """`review-panel` §8 **Fixes**' one sentence that drops or rewords a waiting
    finding the current draft no longer contains."""
    return _sentence(_para("Fixes:"), "no longer contains")


# --- the drop: only the check, before the batch is asked, in every batch ---------------------------


def test_fixes_drops_or_rewords_a_waiting_finding_the_current_draft_no_longer_contains():
    s = _drop()
    assert "a waiting finding the current draft no longer contains" in s, s
    # The case the ticket gives: a later round's fix rewrote or removed what it quotes.
    assert "a later round's fix rewrote or removed the lines it quotes, or the problem in them" in s, s
    assert "dropped from the batch" in s, s
    assert "where the problem is still there, its question reworded to the current text" in s, s
    assert "before the batch is asked" in s, s


def test_only_the_check_drops_a_batch_question_and_one_that_fails_drops_none():
    s = _drop()
    assert "only as its check says" in s, s
    assert "when the check fails, none is dropped" in s, s
    # The session itself never takes from the questions...
    assert "never takes from them" in _para("Fixes:")
    # ...so a check that fails twice leaves the batch asked as it stands.
    failed = _sentence(_para("Before each question round"), "If the read fails")
    assert "ask the question round all the same" in failed and "wasn't checked" in failed, failed


def test_the_drop_holds_in_every_batch_an_ordinary_spec_s_and_a_safety_spec_s():
    s = _drop()
    assert s.startswith("In every batch,"), s
    before = " ".join(_sentences(_para("Fixes:"))[: _sentences(_para("Fixes:")).index(s)])
    # The ordinary spec's one batch, after its last round...
    assert "after the last round and before the spec is published" in before
    # ...and the safety spec's, before each next round, both come before the rule.
    assert "A spec under its safety rules gets its batch with each round that raises one" in before


def test_the_check_says_what_to_drop_or_reword_and_its_post_says_which():
    # How the check's findings are handled gains the drop...
    each = _sentence(_para("Before each question round"), "Each finding either")
    assert "drops or rewords its batch question (**Fixes**)" in each, each
    # ...and its post says which findings did (round 1 of #1003, note 7).
    post = _sentence(_para("Before each question round"), "Its post lists the check's findings")
    assert "dropped or reworded its question" in post, post
    # `start`'s "Before each round" agrees, in its findings and in the round's post.
    each = _flatten(_lead(_start_questions(), "Each finding"))
    assert "for the batch, drops or rewords its question (`review-panel` §8, **Fixes**)" in each, each
    post = _sentence(_flatten(_lead(_start_questions(), "Each round")), "For the check before the round")
    assert "dropped or reworded its question" in post, post


def test_the_checker_names_the_kind_for_a_batch_question_the_current_draft_no_longer_fits():
    # Round 3 of #1003, note 3: one with no recommendation fitted none of the
    # four kinds. It is a wrong fact either way, and the read says drop or reword.
    kinds = _checker_section("What to look for")
    assert "a batch question whose finding the current draft no longer contains" in kinds, kinds
    assert "whether or not it has a recommendation" in kinds, kinds
    read = _checker_before_a_round()
    assert "is a wrong fact" in read, read
    assert "drop it, or reword it to the current text where the problem is still there" in read, read


# --- the batch's post names each one dropped, one wording in Fixes and the count -------------------


def test_the_batch_s_post_names_each_finding_it_dropped_with_why():
    s = _sentence(_para("Fixes:"), "Each question round is posted")
    assert f"beside the `{ID}` it asks, and {DROPPED}" in s, s
    s = _sentence(_para("The count across sessions."), "The batch's post names")
    assert f"the `{ID}` it asks, and {DROPPED} (**Fixes**)" in s, s
    assert "so it shows no round a line doesn't name" in s, s


def test_a_batch_left_with_no_question_is_posted_all_the_same():
    s = _sentence(_para("Fixes:"), "no question left")
    assert "posted all the same" in s and f"naming {DROPPED}" in s, s


# --- every place that decides whether a batch finding is open agrees --------------------------------


PLACES = {
    # `review-panel` §8: #999's rule for a session that carries on.
    "the count across sessions": (_carrying_on, "left open or unanswered it is an open finding (**Open findings**)",
                                  f"{NOT_OPEN} was never asked and is not open"),
    # `review-panel` §8: what the "Open findings" comment lists.
    "§8 open findings": (lambda: _sentence(_para("Open findings."), "batch question left open or unanswered"),
                         "is an open finding too", f"{NOT_OPEN} is not"),
    # `start`'s Spec step 2: the "Open findings" comment.
    "start step 2": (lambda: _sentence(_bullet(_spec_path(), "Open findings."), "batch question left open"),
                     "A batch question left open or unanswered is one too", f"{NOT_OPEN} is not"),
    # `start`'s Spec step 3: the tickets an open finding holds.
    "start step 3": (lambda: _sentence(_bullet(_spec_step_3(), "A finding the planning review left open"), "batch question left open"),
                     "A planning review's batch question left open or unanswered is one (step 2)", f"{NOT_OPEN} is not"),
    # The flow's "What's left": a batch question goes to open findings instead.
    "the flow": (lambda: _sentence(_lead(_flow_questions(), "What's left"), "batch question left open"),
                 "A planning review's batch question left open or unanswered is an open finding instead", f"{NOT_OPEN} is neither"),
}


@pytest.mark.parametrize("place", PLACES)
def test_every_place_that_decides_a_batch_finding_is_open_says_a_dropped_one_is_not(place):
    read, open_one, dropped_one = PLACES[place]
    s = read()
    assert open_one in s, s
    assert dropped_one in s, s


def test_the_places_that_route_a_batch_question_route_only_one_left_open():
    # **Records** and **Open findings** send a batch question left open to
    # **Open findings**; a dropped one was never asked, so neither counts it
    # (#965: **The re-read** that also did is gone).
    records = _sentence(_para("Records:"), "the batch, sent after that round")
    assert "a batch question left open goes to **Open findings**" in records, records
    assert "dropped" not in records, records
    s = _sentence(_para("Open findings."), "left open or unanswered")
    assert "the batch's post names as dropped is not" in s, s


@pytest.mark.parametrize("spec", ["ordinary", "under its safety rules"])
def test_a_session_that_carries_on_after_the_batch_never_asks_a_dropped_one_or_counts_it_open(spec):
    s = _carrying_on()
    # It asks, in its batch, only a waiting finding no posted round names, at
    # the batch's time for either kind of spec...
    when = "under its safety rules, before its next round" if spec != "ordinary" else "otherwise after its last round"
    assert when in s, s
    # ...never one the post names, and a dropped one is named, never asked and not open.
    assert "never asks again one a posted question round names" in s, s
    assert f"{NOT_OPEN} was never asked and is not open" in s, s
    # `start`'s step 2 gives the same rule to that session.
    review = _sentence(_spec_path(), "kept for **the batch**")
    assert "asks in its batch each one no posted question round names, never one it names" in review, review
    # Its tickets: an ordinary spec's wait only for an open finding, so a dropped
    # one holds none; a safety spec's, after **Publish with what is open**, get an
    # "Open:" line for each open finding, which a dropped one isn't.
    if spec == "ordinary":
        held = _bullet(_spec_step_3(), "A finding the planning review left open")
        assert "holds only the build tickets it names" in held, held
    else:
        held = _bullet(_spec_step_3(), "A spec under its safety rules")
        assert '"Open:" line for each open finding, whatever it touches' in held, held
    assert f"{NOT_OPEN} is not" in _sentence(_bullet(_spec_path(), "Open findings."), "batch question left open")


def test_start_s_step_2_says_the_check_drops_or_rewords_the_batch():
    s = _sentence(_spec_path(), "kept for **the batch**")
    assert "checked before it's asked, against the current draft too" in s, s
    assert "which drops or rewords one it no longer fits" in s, s
    # Its post names each finding it dropped, as §8's **Fixes** says, so a
    # session that carries on never asks it again (round 1 of #1006, finding 9).
    assert f"posted, beside each question the `{ID}` it asks, and {DROPPED}," in s, s


# --- the changelog -----------------------------------------------------------------------------------


def test_changelog_note_under_unreleased():
    note = entry("#1004")
    assert "dropped" in note
    assert "tests/test_batch_dropped_finding.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
