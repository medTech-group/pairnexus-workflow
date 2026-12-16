"""#1014: a **Change it** reply is posted with the edit's request, sensitive
data left out (spec #956, "An edit after publishing", answer 8; Re-read fix 5).

Split out of #966's pull request #1011. On a spec, `start`'s **Add to an
existing issue** posts the owner's request, drafts the edit, then shows the
change and asks **Make this change (Recommended)** or **Change it**. Round 1 of
#1011 found a **Change it** reply never posted, so the edit's round missed the
owner's typed change; the fix tried there was found in round 2 to leave out the
sensitive-data rule (`CONTRIBUTING.md`, "Nothing the kit posts or logs leaks a
project's secrets or sensitive data"). Here the reply is part of the request:
posted on the spec's issue before the edit's round, word for word, tagged
**the owner's own words**, sensitive data left out and marked as left out, and
§8 says the same. **Make this change** / **Change it** is a routing choice, not
a decision question, as §8's "It asks no decision question before its round"
needs, and `start`'s "Decision questions" names it so.

Read as a text contract through `tests/kit_text.py`'s shared readers (seam 1):
each test reads a sentence and checks what it requires, not its wording.
"""

from changelog_notes import entry
from kit_text import (
    _add_to_an_existing_issue,
    _in_order,
    _planning_para,
    _sentence,
    _start_questions_intro,
)

LEFT_OUT = "any sensitive data (`profile.md`) left out and marked as left out"
TAGGED = "tagged **the owner's own words**"


def _request_post() -> str:
    return _sentence(_add_to_an_existing_issue(), "post their request on the spec's issue")


def _change_it_reply() -> str:
    return _sentence(_add_to_an_existing_issue(), "**Change it** reply")


def _section_8_request() -> str:
    return _sentence(_planning_para("An edit after publishing"), "First post the owner's request")


# --- the request's post (Re-read fix 5) -------------------------------------------


def test_the_request_s_post_leaves_out_sensitive_data_and_marks_it():
    s = _request_post()
    assert "word for word" in s and TAGGED in s, s
    assert LEFT_OUT in s, s


# --- a Change it reply ---------------------------------------------------------------


def test_a_change_it_reply_on_a_spec_is_posted_as_part_of_the_request():
    s = _change_it_reply()
    assert "On a spec" in s, s
    assert "part of their request" in s, s
    assert "post it on the spec's issue" in s, s
    assert "quoted word for word" in s and TAGGED in s, s
    # Round 2 of #1011: the reply's post kept the sensitive-data rule out.
    assert LEFT_OUT in s, s


def test_a_change_it_reply_is_posted_before_the_edit_s_round():
    a = _add_to_an_existing_issue()
    s = _change_it_reply()
    assert "before the edit's round" in s, s
    # On the path, the reply comes after the change is shown, before the round.
    _in_order(a, "**Make this change (Recommended)**", "**Change it** reply", "another planning round")


def test_a_change_it_reply_is_worked_into_the_draft_before_the_yes_is_asked_again():
    s = _change_it_reply()
    assert s.index("work it into the draft") < s.index("ask again"), s


def test_section_8_s_request_sentence_names_a_change_it_reply_the_same_way():
    s = _section_8_request()
    assert "quoted word for word" in s and TAGGED in s and LEFT_OUT in s, s
    assert "**Change it**" in s and "**Add to an existing issue**" in s, s
    # One rule for both: the reply is part of the request, before the round.
    assert "part of it" in s and "before the round" in s, s
    assert s.index("**Change it**") > s.index(LEFT_OUT), s
    # The reply's own clause carries the request's treatment, sensitive data left
    # out: LEFT_OUT before it is the request's clause, not the reply's.
    reply = s[s.index("**Change it**") :]
    same = reply.index("the same way") if "the same way" in reply else reply.find(LEFT_OUT)
    assert same != -1, reply
    assert same < reply.index("as part of it"), reply


def test_section_8_and_start_both_post_the_reply_before_the_round_of_a_routing_choice():
    for where, s in {"§8": _section_8_request(), "start": _change_it_reply()}.items():
        assert "before the" in s and "round" in s, (where, s)
    assert "a routing choice, never a decision question" in _section_8_request()
    assert "a routing choice, never a decision question" in _sentence(
        _add_to_an_existing_issue(), "**Make this change (Recommended)**"
    )


# --- what Make this change / Change it is -------------------------------------------


def test_make_this_change_or_change_it_is_a_routing_choice_not_a_decision_question():
    a = _add_to_an_existing_issue()
    s = _sentence(a, "**Make this change (Recommended)**")
    assert "a routing choice" in s, s
    assert "never a decision question" in s, s
    # §8's edit asks no decision question before its round; the yes comes before it.
    assert "asks no decision question before its round" in a, a


def test_start_s_decision_questions_name_it_among_the_routing_choices():
    intro = _start_questions_intro()
    routing = _sentence(intro, "Routing choices")
    assert "**Make this change**" in routing and "**Change it**" in routing, routing
    assert "**Add to an existing issue**" in routing, routing
    # Its reply on a spec is still posted, as the request is.
    assert "posted as part of their request" in routing, routing
    # Never among the decision questions.
    decisions = _sentence(intro, "the edit's batch")
    assert "Make this change" not in decisions, decisions


# --- the changelog -----------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#1014")
    for words in ("**Change it**", "sensitive data", "routing choice", "answer 8"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_change_it_reply.py" in note
