"""#1009: a planning pull request's answers after its last round are read once
before it's offered (split out of #965's pull request #1008, its rounds 1 and 2:
findings 7 and 11, then 3 and 5). #968 replaced #1009's paragraph, **A pull
request's last question rounds**, whole with **A pull request's one read**: the
pull request's questions after its last round are now its one batch, and the
one read reads what changed since that round. What #1009 settled still holds
there, and is read here as a text contract on `review-panel` §8 and the flow's
"Decision questions", through `tests/kit_text.py`'s shared readers: each test
reads one part and checks what it requires, not its wording (seam 1).
`tests/test_pull_request_asks_once.py` reads the rest of #968's rules."""

from changelog_notes import entry
from kit_text import (
    _flow_bullet,
    _planning_para,
    _sentence,
    _sentences,
)

LEAD = "A pull request's one read."


def _read_once() -> str:
    return _planning_para(LEAD)


# --- seam 1: the read, before the pull request is offered --------------------


def test_a_pull_request_s_answers_after_its_last_round_are_read_before_it_is_offered():
    # Round 1, findings 7 and 11 on #1008: a map decision's ADR pull request
    # whose last round's fix raises a question the owner answers in their own
    # words, changing the ADR, has those answers read before it is offered.
    s = _sentence(_read_once(), "reads once")
    assert "Before it's offered" in s and "asks nothing" in s, s
    # Round 1, findings 5 and 9 on #1009: it reads what changed since the last
    # round, not only the answers' changes: that round's fixes too.
    assert "what changed in it since the commit the last round covered" in s, s
    p = _read_once()
    assert "that round's fixes" in p and "what the batch's answers changed" in p, p
    # The owner's answer in their own words reaches the read, tagged.
    s = _sentence(p, "`answers.md`")
    assert "the batch's post" in s and "**the owner's own words**" in s, s
    assert "the last round's findings" in s, s


def test_before_each_question_round_sends_a_pull_request_s_answers_to_it():
    s = _sentence(_planning_para("Before each question round:"), "never repeated")
    # A spec's draft or an edit still goes to the one read after the last round.
    assert "one read after it (below) for a spec's draft or an edit" in s, s
    assert f"**{LEAD.rstrip('.')}**" in s, s


def test_the_one_read_after_the_last_round_stays_a_spec_s():
    # The pull request's read has its own paragraph: the one read reads a spec's body.
    assert "pull request" not in _planning_para("One read after the last round.")


def test_with_nothing_changed_since_the_last_round_there_is_no_read():
    s = _sentence(_read_once(), "there is no read")
    assert "nothing changed since that commit" in s, s


def test_a_session_that_carries_on_runs_it_once():
    s = _sentence(_read_once(), "carries on")
    assert 'no "One read" post' in s, s


# --- seam 1: where its fixes and what it leaves are listed --------------------


def test_the_flow_lists_a_last_read_s_fixes_in_a_comment_with_what_it_leaves():
    # The flow's two rules §8 agrees with (round 2, findings 3 and 5 on #1008).
    s = _sentence(_flow_bullet("Each read's fixes"), "with no round after it")
    assert "in a comment on the same issue straight after the read, with what it leaves" in s, s
    s = _sentence(_flow_bullet("What's left"), "after a last read")
    assert "for a map decision, its resolution comment" in s, s
    assert "a comment on the spec's issue listing them after" in s, s


def test_its_fixes_and_what_it_leaves_go_where_the_flow_puts_them():
    s = _sentence(_read_once(), "**fix** findings")
    # Both rules are named, and both lists go in one comment on the issue, straight after it.
    assert "**Each read's fixes**" in s and "**What's left**" in s, s
    assert "one comment" in s and "on that issue straight after it" in s, s
    # What it leaves: its ask findings.
    assert "**ask** findings" in s, s
    # Never the pull request's body, which #1009's round 1 fix used.
    for t in _sentences(_read_once()):
        assert "pull request's body" not in t, t


def test_a_spec_session_s_glossary_pull_request_lists_its_fix_and_its_ask_on_the_spec_s_issue():
    # Its read makes one fix and finds one ask: both go in the comment on the
    # spec's issue, where its rounds are counted (§8, **The count across sessions**).
    s = _sentence(_read_once(), "`answers.md`")
    assert "for a spec session's, the spec's issue" in s, s
    s = _sentence(_read_once(), "**fix** findings")
    assert "makes its **fix** findings and lists them, with what's left" in s, s
    # As the flow's **What's left** says for a published spec: a comment on its issue.
    assert "a comment on the spec's issue listing them after" in _flow_bullet("What's left")


def test_a_map_decision_s_adr_pull_request_also_puts_what_s_left_in_its_resolution_comment():
    s = _sentence(_read_once(), "`answers.md`")
    assert "the decision ticket" in s, s
    s = _sentence(_read_once(), "**fix** findings")
    assert "for a map decision, what's left goes into its resolution comment too" in s, s


# --- seam 1: the flow's list of the reads that stay ---------------------------


def test_the_flow_s_reads_that_stay_name_the_pull_request_s_read():
    s = _sentence(_flow_bullet("Not the planning review."), "The reads that stay")
    assert "the one read after the last round, a spec's or a pull request's" in s, s
    # The kept re-reads the sentence allows are a map decision's and a quick ticket's.
    assert "re-reading once only where one is kept" in s, s


# --- the changelog -------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#1009")
    for words in ("re-read", "question rounds", "pull request", "#968"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_pull_request_last_rounds.py" in note
