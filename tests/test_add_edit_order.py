"""#1013: `start`'s **Add to an existing issue** edits a spec in the edit's one
order (spec #956, "An edit after publishing", answer 8).

Split out of #966's pull request #1011. On `main`, **Add to an existing issue**
asked the change's questions first, in a round of their own, then edited, then
ran the edit's round. `review-panel` §8 **An edit after publishing** and
`start`'s **Edit the spec first** give an edit one order: the owner's request
posted, the edit drafted, its round, one batch of the three kinds from the
request and the round, the one read, then the save. Round 2 of #1011 found the
reorder tried there closing a finding and readying its tickets before the
batch, the one read and the save, so a stop before the save left a ticket ready
against the unfixed body: here a finding's change and its tickets wait for the
save.

Read as a text contract on the path through `tests/kit_text.py`'s shared
readers (seam 1): each test reads the path, or one sentence of it, and checks
what it requires, not its wording. The **Change it** reply is #1014's.
"""

import pytest

from changelog_notes import entry
from kit_text import (
    _add_to_an_existing_issue,
    _bullet,
    _edit_the_spec_first,
    _in_order,
    _planning_para,
    _sentence,
    _spec_step_3,
    _start_questions_intro,
)

# §8's order, as each step is named on the path: the request posted, the edit
# drafted, its round, the batch, the one read, the save.
ORDER = (
    ("request", "post their request on the spec's issue"),
    ("draft", "draft the edit"),
    ("round", "another planning round"),
    ("batch", "one batch"),
    ("one read", "the one read"),
    ("save", "the edited body is saved"),
)


def _add() -> str:
    return _add_to_an_existing_issue()


# --- answer 8: no separate first round -----------------------------------------


def test_add_to_an_existing_issue_loses_its_separate_first_question_round():
    a = _add()
    assert "ask the questions the change raises first" not in a, a
    assert "the questions the change raises" not in a, a
    s = _sentence(a, "before its round")
    # Round 1 of #1013, finding 7: "asks nothing" clashed with the
    # **Make this change** question asked before the round; as §8 says, it is
    # no decision question.
    assert "asks no decision question before its round" in s, s
    assert "asks nothing" not in a, a
    # Neither edit path in start asks a question round before its round.
    assert "asking nothing before its round" in _edit_the_spec_first()


def test_start_s_decision_questions_name_its_questions_as_the_edit_s_batch():
    intro = _start_questions_intro()
    assert "the questions of **Add to an existing issue**" not in intro, intro
    s = _sentence(intro, "the edit's batch")
    assert "**Edit the spec first**" in s and "**Add to an existing issue** on a spec" in s, s


# --- §8's order ----------------------------------------------------------------


def test_add_to_an_existing_issue_runs_in_section_8_s_order():
    _in_order(_add(), *(w for _, w in ORDER))
    # §8 and Edit the spec first point to the same order.
    assert "(`review-panel` §8, **An edit after publishing**)" in _sentence(_add(), "one batch")


def test_the_order_check_fails_with_the_steps_out_of_order():
    # The check itself: with the steps as main had them (the questions first,
    # the save before the round), it fails.
    main = (
        "post their request on the spec's issue. one batch first. draft the edit. "
        "the edited body is saved. another planning round. the one read."
    )
    with pytest.raises(AssertionError):
        _in_order(main, *(w for _, w in ORDER))


@pytest.mark.parametrize("words", [w for _, w in ORDER])
def test_each_step_of_the_order_is_named_once(words):
    assert _add().count(words) == 1, words


def test_the_batch_holds_the_three_kinds_from_the_request_and_the_round():
    s = _sentence(_add(), "one batch")
    assert "three kinds" in s and "request" in s and "round" in s, s
    assert "checked before it's asked" in s, s
    assert "posted on the spec's issue as soon as it's answered, tagged" in s, s
    # Under its safety rules, with each round, the request's counting as its first round's.
    assert "under its safety rules, with each round that raises one" in s, s
    assert "its request's counting as its first round's" in s and "before the next round" in s, s


def test_the_request_is_posted_tagged_before_the_draft():
    s = _sentence(_add(), "post their request on the spec's issue")
    assert "tagged" in s, s
    assert s.index("post their request") < s.index("draft the edit"), s


def test_the_change_is_shown_for_the_yes_after_it_is_drafted():
    a = _add()
    assert a.index("draft the edit") < a.index("**Make this change (Recommended)**")


# --- a finding's change waits for the save ----------------------------------------


def _findings() -> str:
    return _sentence(_add(), "confirms fixed")


def test_a_finding_s_change_and_its_tickets_wait_for_the_save():
    a = _add()
    s = _findings()
    # The sentence that opens or closes a finding comes after the save.
    assert a.index("the edited body is saved") < a.index(s)
    assert "only once it is saved" in s.lower(), s
    assert '"Open findings"' in s and "tickets" in s, s
    # Both kinds wait: one left open and one confirmed fixed.
    assert "leaves open" in s and "confirms fixed" in s, s


def test_a_stop_before_the_save_leaves_no_ticket_ready():
    s = _findings()
    assert "a stop before the save" in s and "readied no ticket" in s, s


def test_section_8_posts_what_an_edit_leaves_open_only_once_it_is_saved():
    # Round 1 of #1013, finding 1: §8 posted what the edit's round leaves open
    # "with its record", which read as at the round, while this path waits for
    # the save. §8 now waits for the save too, and this path points to it.
    s = _sentence(_planning_para("An edit after publishing"), "No second round follows it")
    assert "once the edited body is saved" in s, s
    assert s.index("once the edited body is saved") < s.index('"Open findings" comment'), s
    assert "(`review-panel` §8, **An edit after publishing**)" in _findings()


def test_a_finding_whose_question_isn_t_the_owner_s_closes_only_once_the_edit_is_saved():
    # Round 1 of #1013, finding 5: **Closing an open finding** and §8 closed a
    # finding whose question isn't the owner's, and readied its tickets, once
    # the edit's round confirmed it, before the batch, the one read and the
    # save. Each now closes it only once the edited body is saved.
    places = {
        "§8 Open findings": _planning_para("Open findings."),
        "start": _bullet(_spec_step_3(), "Closing an open finding"),
    }
    for where, text in places.items():
        s = _sentence(text, "once the edit's one round")
        assert "question isn't the owner's" in s, (where, s)
        assert "and the edited body is saved" in s, (where, s)
    s = _sentence(_planning_para("An edit after publishing"), "confirms fixed")
    assert "once the edited body is saved" in s, s


def test_a_finding_whose_question_isn_t_the_owner_s_stays_open_when_the_one_read_finds_its_fix_wrong():
    # Round 2 of #1013, finding 2: a fix the one read finds wrong is open
    # (§8 **Open findings**), yet the closing rule for a finding whose question
    # isn't the owner's closed it at the save all the same, readying its
    # tickets. Each place that closes it now carries the one-read exception the
    # owner's questions carry.
    assert "a fix or line the one read found wrong" in _planning_para("Open findings.")
    places = {
        "§8 Open findings": _sentence(_planning_para("Open findings."), "once the edit's one round"),
        "start Closing an open finding": _sentence(
            _bullet(_spec_step_3(), "Closing an open finding"), "once the edit's one round"
        ),
        "§8 An edit after publishing": _sentence(_planning_para("An edit after publishing"), "confirms fixed"),
        "Add to an existing issue": _sentence(_add(), "confirms fixed"),
    }
    for where, s in places.items():
        assert "unless the edit's one read found its fix wrong" in s, (where, s)


def test_the_tickets_the_change_touches_are_changed_after_the_save():
    a = _add()
    assert a.index("the edited body is saved") < a.index("change them the same way")


def test_no_finding_is_opened_or_closed_before_the_save():
    a = _add()
    before = a[: a.index("the edited body is saved")]
    for words in ("is closed", "joins the spec's \"Open findings\"", "`ready-for-agent`"):
        assert words not in before, words


def test_step_2_saves_a_spec_s_edit_only_after_its_round_batch_and_one_read():
    s = _sentence(_add(), "Edit it on yes")
    assert "saving a spec's body as published before the edit is saved" in s, s
    later = _sentence(_add(), "is saved only in step 3")
    assert "round" in later and "batch" in later and "one read" in later, later


def test_closing_an_open_finding_and_section_8_close_at_the_save_too():
    # The order to match: what Add to an existing issue now says agrees with them.
    assert "when the edited body is saved" in _sentence(_planning_para("Open findings."), "It is closed when")
    assert "the edited body is saved after it" in _planning_para("An edit after publishing")


# --- the changelog -----------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#1013")
    for words in ("Add to an existing issue", "answer 8", "save"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_add_edit_order.py" in note
