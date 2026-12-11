"""#937 (split out of #899): the flow's §2 names a spec under its safety rules,
pointing to `review-panel` §8, within the hook's flow budget.

§2 item 1 says the rule as §8's **Rounds**, **Open findings** and **An edit
after publishing** say it, so nothing in §2 contradicts §8. Room was made by
shortening the flow's opening (**Starting**, **Handovers**) where `start`
already says the same; the tests below check `start` still says what was taken
out. The hook's first flow context still reaches §2 whole without raising
`FLOW_BUDGET` (`tests/test_flow_structural_lines.py` checks that at a
219-character project path; the test here checks this sentence is in it)."""

import pytest

from changelog_notes import entry
from kit_text import START, _between, _flatten, _planning, _read
from test_flow_structural_lines import _first_context

FLOW = "docs/flow.md"
LINE = '"Safety rules this touches:"'


def _s2_item_1() -> str:
    return _flatten(_between(_read(FLOW), "\n## 2. ", "\n2. Follow `to-tickets`"))


def _safety_sentence() -> str:
    item = _s2_item_1()
    assert item.count("A spec under its safety rules") == 1
    return "A spec under its safety rules" + item.split("A spec under its safety rules", 1)[1].split(". ", 1)[0]


def _opening() -> str:
    return _flatten(_read(FLOW).split("\n## 1. ", 1)[0])


# --- §2 item 1 says the rule, pointing to §8 --------------------------------


def test_flow_2_names_a_spec_under_its_safety_rules_by_its_line_and_points_to_section_8():
    s = _safety_sentence()
    assert LINE in s
    assert "(`review-panel` §8)" in s


def test_its_rounds_go_on_until_one_has_no_finding_of_the_six_kinds():
    s = _safety_sentence()
    assert "until one has no finding of the six kinds" in s
    # and §8 says the same
    assert "its rounds go on past `run.review_rounds` until one has no finding of the six kinds" in _flatten(_planning())


def test_the_owner_chooses_after_five_rounds_or_run_review_rounds_when_higher():
    # Round 3 of #932: "after five rounds" alone contradicted §8's "(or `run.review_rounds`, when that is higher)".
    s = _safety_sentence()
    assert "the owner choosing after five (or `run.review_rounds`, if higher)" in s
    assert "after five rounds (or `run.review_rounds`, when that is higher)" in _flatten(_planning())


def test_an_edit_to_such_a_spec_gets_rounds_too_not_one():
    s = _safety_sentence()
    assert "gets rounds, an edit's too, until one has no finding" in s
    edit = _flatten(_planning()).split("**An edit after publishing**", 1)[1]
    assert "An edit to a spec under its safety rules gets rounds until one has no finding of the six kinds, not the one round" in edit


def test_all_its_tickets_wait_until_then():
    s = _safety_sentence()
    assert "all its tickets waiting till then" in s
    assert "every build ticket of a spec under its safety rules waits" in _flatten(_planning())


def test_the_sentence_follows_the_edit_s_one_round_as_its_exception():
    # The one round other edits get stays said, and the exception comes right after it.
    item = _s2_item_1()
    assert "an edit after the review makes the spec read as unreviewed until its one round. A spec under its safety rules" in item


# --- the hook's first flow context still carries it --------------------------


@pytest.mark.parametrize("length", [20, 90, 219])
def test_the_hook_s_first_flow_context_carries_the_sentence_whole(tmp_path, monkeypatch, length):
    out = _flatten(_first_context(tmp_path, monkeypatch, length))
    assert _safety_sentence() in out
    assert 'It stops before "Decision questions"' in out


# --- what the opening gave up is still said in `start` -----------------------


def test_starting_still_names_start_and_the_reminder():
    opening = _opening()
    assert "the `start` skill begins at the first message (or `/start`): it asks what we're working on and files the plan as issues" in opening
    assert "At each later message of an attended session, the kit's hook adds a one-line reminder to plan new work first" in opening


def test_start_says_it_splits_a_request_into_items_with_a_path_for_each():
    # taken out of **Starting**: "with choices, splits a request into items, proposes a path for each"
    desc = _read(START).split("\ndescription: ", 1)[1].split("\n", 1)[0]
    assert "ask what we're working on with clickable choices, split a request into items, propose a path for each" in desc


def test_start_says_what_the_later_messages_reminder_asks():
    # taken out of **Starting**: "new work that isn't part of the plan or ticket already agreed is split into items and the plan agreed first"
    later = _flatten(_between(_read(START), "\n**Later messages.**", "\n## "))
    assert "new work that isn't part of the plan or ticket already agreed in this session is split into items with a path for each and the plan agreed first" in later


def test_handovers_still_point_to_start_which_offers_every_next_step():
    # taken out of **Handovers**: the list of steps ("after an interview, a spec, a breakdown, a charted map,
    # a light item and finding a bug's cause"), which `start` gives step by step
    handovers = _flatten(_between(_read(FLOW), "\n**Handovers.**", "\n## 1. "))
    assert "your recommendation first: `start` lists them for each step" in handovers
    assert "After a map decision or a build, recommend a fresh session" in handovers
    text = _flatten(_read(START))
    assert "At every step below, the next step is a question with options." in text
    assert "**After a heavy item** (a spec with its tickets, a build, a map), recommend a fresh session for the next one" in text


# --- the changelog -------------------------------------------------------------


def test_the_changelog_says_so_under_unreleased():
    note = _flatten(entry("#937"))
    assert "§2" in note and "safety rules" in note
    assert "**Starting**" in note and "**Handovers**" in note
