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
    _edit_the_spec_first,
    _planning_para,
    _sentence,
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


def _out_of_order(text: str, order=ORDER) -> list[str]:
    """The steps of `order` the text names out of order, or missing: empty when
    each is named once, after the one before it."""
    problems = []
    last = -1
    for name, words in order:
        if text.count(words) != 1:
            problems.append(f"{name}: named {text.count(words)} times ({words!r})")
            continue
        at = text.index(words)
        if at < last:
            problems.append(f"{name}: before the step it follows")
        last = max(last, at)
    return problems


# --- answer 8: no separate first round -----------------------------------------


def test_add_to_an_existing_issue_loses_its_separate_first_question_round():
    a = _add()
    assert "ask the questions the change raises first" not in a, a
    assert "the questions the change raises" not in a, a
    s = _sentence(a, "before its round")
    assert "asks nothing before its round" in s, s
    # Neither edit path in start asks a question round before its round.
    assert "asking nothing before its round" in _edit_the_spec_first()


def test_start_s_decision_questions_name_its_questions_as_the_edit_s_batch():
    intro = _start_questions_intro()
    assert "the questions of **Add to an existing issue**" not in intro, intro
    s = _sentence(intro, "the edit's batch")
    assert "**Edit the spec first**" in s and "**Add to an existing issue** on a spec" in s, s


# --- §8's order ----------------------------------------------------------------


def test_add_to_an_existing_issue_runs_in_section_8_s_order():
    assert _out_of_order(_add()) == []
    # §8 and Edit the spec first point to the same order.
    assert "(`review-panel` §8, **An edit after publishing**)" in _sentence(_add(), "one batch")


def test_the_order_check_fails_with_the_steps_out_of_order():
    # The check itself: with the steps as main had them (the questions first,
    # the save before the round), it fails.
    main = (
        "post their request on the spec's issue. one batch first. draft the edit. "
        "the edited body is saved. another planning round. the one read."
    )
    problems = _out_of_order(main)
    assert any(p.startswith("batch:") for p in problems), problems
    assert any(p.startswith("save:") for p in problems), problems
    # A step left out fails too.
    assert _out_of_order("draft the edit. another planning round.")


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
