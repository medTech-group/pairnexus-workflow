"""#1009: a planning pull request's question rounds sent after its last round
get one re-read before it's offered (split out of #965's pull request #1008,
its rounds 1 and 2: findings 7 and 11, then 3 and 5), read as a text contract
on `review-panel` §8 and the flow's "Decision questions", through
`tests/kit_text.py`'s shared readers: each test reads one part and checks what
it requires, not its wording (seam 1)."""

from changelog_notes import entry
from kit_text import (
    _flow_bullet,
    _planning_para,
    _sentence,
    _sentences,
)

LEAD = "A pull request's last question rounds."


def _reread() -> str:
    return _planning_para(LEAD)


# --- seam 1: the re-read, before the pull request is offered -----------------


def test_a_pull_request_s_question_rounds_after_its_last_round_get_one_re_read():
    # Round 1, findings 7 and 11 on #1008: a map decision's ADR pull request
    # whose last round's fix raises a question the owner answers in their own
    # words, changing the ADR, has those answers read before it is offered.
    s = _sentence(_reread(), "get one re-read")
    assert "question rounds sent after its last round" in s, s
    assert "before it's offered" in s, s
    # Round 1, findings 5 and 9 on #1009: it reads what changed since the last
    # round's diff, not only the answers' changes: that round's fixes, and the
    # fixes those rounds' checks made outside them, which no read has seen
    # (`planning-checker`'s **A re-read**), given as its report and posts list them.
    assert "only what changed in the pull request since its last round's diff" in s, s
    assert "that round's fixes" in s and "those rounds' checks' fixes" in s, s
    assert "what their answers changed" in s, s
    assert "the fixes the last round's report lists" in s and "those rounds' posts" in s, s
    assert "asks nothing" in s, s
    # The owner's answer in their own words reaches the read, tagged.
    assert "`answers.md`" in s and "**the owner's own words**" in s, s
    assert "`planning-checker`" in s and "-reread-" in s, s


def test_before_each_question_round_sends_a_pull_request_s_last_rounds_to_it():
    s = _sentence(_planning_para("Before each question round:"), "never repeated")
    # A spec's draft or an edit still goes to the one read after the last round.
    assert "one read after it (below) for a spec's draft or an edit" in s, s
    assert f"**{LEAD.rstrip('.')}**" in s and "pull request" in s, s


def test_the_one_read_after_the_last_round_stays_a_spec_s():
    # The re-read is the pull request's own: the one read reads a spec's body.
    assert "pull request" not in _planning_para("One read after the last round.")


def test_with_no_question_round_after_the_last_round_there_is_no_re_read():
    s = _sentence(_reread(), "there is no re-read")
    assert "no question round after the last round" in s, s


def test_a_session_that_carries_on_runs_it_once():
    s = _sentence(_reread(), "carries on")
    assert 'no "Re-read" post' in s, s


# --- seam 1: where its fixes and what it leaves are listed --------------------


def test_the_flow_lists_a_last_read_s_fixes_in_a_comment_with_what_it_leaves():
    # The flow's two rules §8 agrees with (round 2, findings 3 and 5 on #1008).
    s = _sentence(_flow_bullet("Each read's fixes"), "with no round after it")
    assert "in a comment on the same issue straight after the read, with what it leaves" in s, s
    s = _sentence(_flow_bullet("What's left"), "after a last read")
    assert "for a map decision, its resolution comment" in s, s
    assert "a comment on the spec's issue listing them after" in s, s


def test_its_fixes_and_what_it_leaves_go_where_the_flow_puts_them():
    s = _sentence(_reread(), "**fix** findings")
    # Both rules are named, and both lists go in one comment on the issue, straight after it.
    assert "**Each read's fixes**" in s and "**What's left**" in s, s
    assert "one comment" in s and "on that issue straight after it" in s, s
    # What it leaves: its ask findings, and the questions left open or unanswered.
    assert "**ask** findings" in s and "left open or unanswered" in s, s
    # Never the pull request's body, which round 1's fix used.
    for t in _sentences(_reread()):
        assert "pull request's body" not in t, t


def test_a_spec_session_s_glossary_pull_request_lists_its_fix_and_its_ask_on_the_spec_s_issue():
    # Its read makes one fix and finds one ask: both go in the comment on the
    # spec's issue, where its question rounds were posted (§8, **Fixes**).
    s = _sentence(_reread(), "get one re-read")
    assert "for a spec session's, the spec's issue" in s, s
    s = _sentence(_reread(), "**fix** findings")
    assert "makes its **fix** findings and lists them, with what's left" in s, s
    # As the flow's **What's left** says for a published spec: a comment on its issue.
    assert "a comment on the spec's issue listing them after" in _flow_bullet("What's left")


def test_a_map_decision_s_adr_pull_request_also_puts_what_s_left_in_its_resolution_comment():
    s = _sentence(_reread(), "get one re-read")
    assert "the decision ticket" in s, s
    s = _sentence(_reread(), "**fix** findings")
    assert "for a map decision, what's left goes into its resolution comment too" in s, s


# --- seam 1: the flow's list of the reads that stay ---------------------------


def test_the_flow_s_reads_that_stay_name_the_pull_request_s_re_read():
    s = _sentence(_flow_bullet("Not the planning review."), "The reads that stay")
    assert "a planning pull request's re-read of its last question rounds" in s, s
    # It is one of the kept re-reads the sentence allows.
    assert "re-reading once only where one is kept" in s, s


# --- the changelog -------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#1009")
    for words in ("re-read", "question rounds", "pull request", "#968"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_pull_request_last_rounds.py" in note
