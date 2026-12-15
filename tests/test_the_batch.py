"""#964 (spec #956, "The batch"; answer 3): the owner's questions after a spec's
draft come together, once, read as text contracts (seam 1).

The questions of the three kinds a spec's planning rounds raise (#963) wait for
one batch, asked after the last round and before the spec is published. Until
then each finding behind one waits for the owner: later rounds don't report it
again, and a round with no other finding of the six kinds is clean. A spec under
its safety rules gets its batch with each round that raises one, before the next
round (ADR 0003 item 4). A batch question left open is an open finding. As the
other planning text tests do, each test reads one part of a document with
`tests/kit_text.py`'s shared readers and checks what it requires rather than its
exact wording."""

import re

from changelog_notes import entry
from kit_text import (
    _bullet,
    _entry_what,
    _flatten,
    _flow_questions,
    _flow_questions_intro,
    _lead,
    _planning,
    _read,
    _sentence,
    _spec_path,
    _start_questions,
    _start_questions_intro,
)


def _para(lead: str) -> str:
    """A bold-led paragraph of `review-panel` §8, flattened."""
    return _flatten(_lead(_planning(), lead))


# --- §8 Fixes: the batch, and the findings waiting for it --------------------------


def test_fixes_sends_the_three_kinds_to_one_batch_after_the_last_round():
    s = _sentence(_para("Fixes:"), "**the batch**")
    assert "three kinds" in s or "these questions" in s, s
    assert re.search(r"after the last round and before the spec is published", s), s


def test_a_finding_sent_to_the_batch_is_listed_as_waiting_in_previous_md_and_the_report():
    s = _sentence(_para("Fixes:"), "waiting for the owner")
    assert "`previous.md`" in s and "next round" in s, s
    # The round's report lists them too, so a session that stops before the batch keeps them.
    assert "the handover" in s and "the pull request's body" in s, s


def test_a_draft_s_result_line_posts_its_findings_waiting_for_the_batch_for_a_later_session():
    # Round 1's finding 10: the handover isn't posted, so a session that carries on read none.
    s = _sentence(_para("The count across sessions."), "waiting for the batch")
    assert "result line" in s, s
    for part in ("its kind", "the lines it quotes", "its question"):
        assert part in s, part
    assert "`profile.md`" in s and "marked as left out" in s, s
    assert "a session that carries on asks them in the batch" in s, s
    assert "result line" in _sentence(_para("Fixes:"), "waiting for the owner")
    s = _sentence(_spec_path(), "anything still open after the last round")
    assert "asks the batch on the findings the result lines list" in s, s


def test_a_spec_under_its_safety_rules_gets_its_batch_with_each_round_that_raises_one():
    for lead in ("Fixes:", "Rounds:", "Safety rules this touches."):
        s = _sentence(_para(lead), "with each round that raises one")
        assert "batch" in s and "before the next round" in s, (lead, s)
        assert "safety rules" in s or lead == "Safety rules this touches.", (lead, s)


def test_the_batch_waits_for_its_check_and_offers_leave_them_open():
    s = _sentence(_para("Fixes:"), "**Before each question round**")
    assert "batch" in s and "waits for its check" in s, s
    assert "**Leave them open**" in s, s


def test_the_batch_is_posted_with_the_current_rounds():
    s = _sentence(_para("Fixes:"), "goes where the answers are posted")
    assert "batch" in s, s
    for place in ("decision ticket", "item's issue", "map's Destination item", "spec's issue"):
        assert place in s, place


# --- §8 What blocks and A later round's briefs ----------------------------------------


def test_a_round_whose_only_findings_wait_for_the_batch_is_clean():
    s = _sentence(_para("What blocks."), "waiting for the batch")
    assert "doesn't count" in s, s
    assert "a round with no other finding of the six kinds is clean" in s, s


def test_a_safety_spec_s_finding_sent_to_its_batch_still_counts_so_the_next_round_reads_the_answers():
    # Round 1's findings 5 and 9: the clean-round exemption leaves out a spec under its safety rules.
    s = _sentence(_para("What blocks."), "the next round runs and reads the answers")
    assert "spec under its safety rules" in s and "batch" in s and "counts" in s, s
    assert "doesn't count" not in s, s


def test_records_leave_a_round_clean_when_its_only_findings_wait_for_the_batch():
    # Round 1's finding 11: Records' clean rule matches What blocks.
    s = _sentence(_para("Records:"), "notes alone leave it `--clean`")
    rule = re.search(r"\(`--not-clean`, for either record, only when .*?notes alone leave it `--clean`", s)
    assert rule and "waiting for the batch" in rule[0] and "**What blocks**" in rule[0], s


def test_a_later_round_doesn_t_report_a_finding_waiting_for_the_owner_again():
    s = _sentence(_para("A later round's briefs"), "waiting for the owner")
    assert "`previous.md`" in s, s
    assert re.search(r"(never|not) report(ing)? it again", s), s


# --- open findings ------------------------------------------------------------------------


def test_a_batch_question_left_open_or_unanswered_is_an_open_finding():
    s = _sentence(_para("Open findings."), "batch question")
    assert "left open or unanswered" in s and "open finding" in s, s
    # It holds the tickets whose criteria it touches, or all of them when it touches none.
    s = _sentence(_para("Open findings."), "touches none")
    assert "holds all the spec's tickets" in s, s


def test_records_send_a_batch_question_left_open_to_open_findings_not_further_notes():
    # Round 1's finding 12: Further Notes holds no ticket; an open finding does.
    s = _sentence(_para("Records:"), "re-read")
    assert "Further Notes" in s, s
    assert re.search(r"batch question left open going to \*\*Open findings\*\* instead", s), s


def test_start_s_step_3_holds_tickets_for_a_batch_question_left_open():
    b = _bullet(_spec_path(), "A finding the planning review left open")
    s = _sentence(b, "batch question")
    assert "left open or unanswered" in s, s


def test_start_s_open_lines_under_planning_review_leave_sensitive_data_out():
    b = _bullet(_spec_path(), "A finding the planning review left open")
    s = _sentence(b, "Sensitive data")
    assert '"Open:" line' in s and "`## Planning review`" in s, s
    assert "`profile.md`" in s and "marked as left out" in s, s


def test_start_s_step_2_counts_a_batch_question_left_open_among_open_findings():
    s = _sentence(_bullet(_spec_path(), "Open findings."), "batch question")
    assert "left open or unanswered" in s, s


# --- start's Spec step 2: the batch in place of a fix's question rounds ----------------


def test_start_s_step_2_sends_a_fix_s_question_to_the_batch():
    s = _sentence(_spec_path(), "A fix that would change what a decision means")
    assert "**the batch**" in s and "after the last round" in s, s
    assert "**Leave them open**" in s, s
    # A spec under its safety rules: with each round that raises one.
    assert "with each round that raises one" in s, s


def test_start_s_handover_names_the_findings_waiting_for_the_batch():
    s = _sentence(_spec_path(), "anything still open after the last round")
    assert "waiting for the batch" in s, s


# --- the Decision questions in start, next and the flow ------------------------------


def test_start_s_decision_questions_name_the_batch():
    q = _start_questions()
    assert "the batch" in _sentence(_start_questions_intro(), "**Fixes**")
    s = _sentence(_lead(q, "Each round"), "current rounds")
    assert s.startswith("The batch"), s


def test_next_s_decision_questions_name_the_batch():
    q = _flatten(_lead(_read("skills/next/SKILL.md"), "Decision questions"))
    assert "the batch" in _sentence(q, "**Fixes**")
    assert _sentence(q, "current rounds").startswith("The batch")
    assert "fix questions" not in q


def test_the_flow_s_decision_questions_name_the_batch():
    assert "the batch" in _sentence(_flow_questions_intro(), "**Fixes**")
    assert "batch" in _flatten(_lead(_flow_questions(), "Each read's fixes"))
    s = _sentence(_flatten(_lead(_flow_questions(), "What's left")), "batch")
    assert "open finding" in s and "**Open findings**" in s, s


# --- the glossary and the changelog ------------------------------------------------------


def test_the_glossary_says_what_the_batch_is():
    what = _flatten(_entry_what("The batch"))
    assert "[spec](#spec)" in what and "together" in what and "once" in what, what
    assert len(_read("docs/glossary.md")) < 6500


def test_changelog_note_under_unreleased():
    note = entry("#964")
    assert "the batch" in note
    assert "tests/test_the_batch.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
