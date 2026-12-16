"""#966: an edit after publishing asks once, before it is saved (spec #956,
"The batch", "An edit after publishing"; answer 8, Re-read fixes 3 and 5).

The session posts the owner's request on the spec's issue, tagged, drafts the
edit, writes what isn't one of the three kinds as "Decided for you" lines, runs
the edit's round, then asks one batch holding the three kinds from both the
request and the round, then the one read, then saves the edit. `start`'s
**Add to an existing issue** and **Edit the spec first** lose their separate
first question round.

Read as a text contract on `review-panel` §8 **An edit after publishing**,
`start`'s two places and the flow's "Decision questions", through
`tests/kit_text.py`'s shared readers: each test reads one part and checks what
it requires, not its wording, so a later rewording that keeps the rule passes
(seam 1). The batch, its check, **Leave them open**, D-line numbering and the
one read are §8's own rules, so the edit names them rather than restating them.
"""

from changelog_notes import entry
from kit_text import (
    _add_to_an_existing_issue,
    _add_to_an_existing_issue_step,
    _bullet,
    _edit_the_spec_first,
    _flow_bullet,
    _flow_questions_intro,
    _planning_para,
    _sentence,
    _sentences,
    _spec_step_3,
    _start_questions_intro,
)

EDIT = "An edit after publishing"


def _edit() -> str:
    return _planning_para(EDIT)


def _in_order(text: str, *words: str) -> None:
    at = [text.index(w) for w in words]
    assert at == sorted(at), list(zip(words, at))


# --- §8: the order ---------------------------------------------------------------


def test_the_request_is_posted_first_tagged_with_sensitive_data_left_out():
    s = _sentence(_edit(), "request for the change")
    assert "spec's issue" in s and "word for word" in s, s
    assert "**the owner's own words**" in s, s
    # Re-read fix 5: the request post leaves sensitive data out, and says so.
    assert "`profile.md`" in s and "marked as left out" in s, s
    # So the edit's round reads it.
    assert "round reads it" in s, s


def test_an_edit_asks_nothing_before_its_round():
    # Answer 8: no separate first question round. Round 1, finding 13: no
    # decision question, since `start`'s **Make this change** is a routing choice.
    s = _sentence(_edit(), "before its round")
    assert "asks no decision question" in s, s


def test_the_request_posted_holds_a_change_it_reply_word_for_word():
    # Round 1, finding 7: what the owner types at **Change it** is their request
    # too, so the round and the batch read it.
    s = _sentence(_edit(), "request for the change")
    assert "**Change it**" in s and "word for word" in s, s
    assert s.index("**Change it**") < s.index("round reads it"), s


def test_the_order_is_request_draft_d_lines_round_batch_one_read_save():
    # From the sentence saying it asks nothing first: the paragraph names the
    # one read earlier, for fixes made after its round.
    e = _edit()
    e = e[e.index(_sentence(e, "before its round")):]
    _in_order(
        e,
        "request for the change",
        "draft the edit",
        '"Decided for you" line',
        "run its round",
        "one batch",
        "(**One read after the last round**)",
        "saved after it",
    )


def test_what_isn_t_one_of_the_three_kinds_is_a_d_line_numbered_as_section_8_says():
    s = _sentence(_edit(), "draft the edit")
    assert "three kinds" in s and '"Decided for you" line' in s, s
    # Re-read fix 3: named, not restated.
    assert "(**Decided for you**)" in s and "numbered on" in s, s
    # §8's numbering counts earlier edits.
    assert "earlier edits" in _sentence(_planning_para("Decided for you."), "numbered on from")


def test_one_batch_holds_the_three_kinds_from_the_request_and_the_round():
    s = _sentence(_edit(), "one batch")
    assert "three kinds" in s and "request" in s and "round" in s, s
    # The batch, its check and Leave them open are §8's, named.
    assert "(**Fixes**)" in s, s
    assert "checked before it's asked (**Before each question round**)" in s, s
    assert "**Leave them open**" in s, s
    assert "posted on the spec's issue as soon as it's answered" in s, s
    # Other edits: one batch after the round, with no round for its answers.
    assert "safety rules" not in s, s


def test_under_its_safety_rules_the_request_s_questions_keep_the_rounds_going():
    # Round 1, finding 11: the request's three kinds count as its first round's
    # findings whose question goes to the batch, so the next round reads the
    # answers against the rules, as **What blocks** says of a round's.
    s = _sentence(_edit(), "request's three kinds")
    assert s.startswith("For a spec under its safety rules"), s
    assert "each round that raises one" in s and "before the next round" in s, s
    assert "first round's findings whose question goes to its batch" in s, s
    assert "next round runs and reads the answers (**What blocks**)" in s, s
    blocks = _sentence(_planning_para("What blocks."), "a finding whose question goes to its batch counts")
    assert "safety rules" in blocks and "next round runs and reads the answers" in blocks, blocks
    # Other edits keep their one round.
    assert "not the one round other edits get" in _edit()


def test_a_batch_question_left_open_is_an_open_finding_by_section_8_s_rule():
    # Named by **Open findings**, not restated: whichever round raised it.
    s = _sentence(_planning_para("Open findings."), "batch question left open or unanswered")
    assert "whichever round raised it" in s, s
    assert "**Open findings**" in _edit()


def test_the_one_read_comes_before_the_edit_is_saved():
    s = _sentence(_edit(), "saved after it")
    assert "(**One read after the last round**)" in s, s
    one_read = _planning_para("One read after the last round.")
    assert "for an edit after publishing, before its body is saved" in one_read


def test_the_old_question_rounds_before_the_round_are_gone():
    e = _edit()
    assert "Each of its question rounds" not in e
    assert "Its question rounds get no re-read" not in e
    assert "`start`'s \"Before each round\"" not in e


def test_the_batch_s_check_reads_the_edit_s_request():
    before = _planning_para("Before each question round:")
    s = _sentence(before, "the change they asked for in an edit after publishing")
    assert "**the owner's own words**" in s, s


# --- start's two places ----------------------------------------------------------


def test_edit_the_spec_first_asks_one_batch_after_its_round():
    b = _edit_the_spec_first()
    assert "asking nothing before its round" in b, b
    s = _sentence(b, "one batch")
    assert "three kinds" in s and "after its round" in s and "before it is saved" in s, s
    assert "checked before it's asked" in s and "tagged" in s, s
    assert "(`review-panel` §8, **An edit after publishing**)" in s, s
    # The request is posted first, tagged.
    assert b.index("request") < b.index("one batch")
    assert "each round checked before it's asked" not in b


def test_add_to_an_existing_issue_posts_the_request_and_asks_make_this_change():
    step = _add_to_an_existing_issue_step(1)
    assert step.startswith("On a spec"), step
    s = _sentence(step, "post their request")
    assert "spec's issue" in s and "word for word" in s and "**the owner's own words**" in s, s
    assert "`profile.md`" in s and "marked as left out" in s, s
    assert "asks no decision question before its round" in s, s
    # Its old first question round is gone, and its batch waits for step 3.
    assert "ask the questions the change raises first" not in step
    assert "batch" not in step, step
    # The change is shown for the yes after the request is posted.
    assert step.index("request") < step.index("**Make this change (Recommended)**")


def test_make_this_change_is_a_routing_choice_and_a_change_it_reply_is_posted():
    # Round 1, findings 7 and 13.
    s = _sentence(_add_to_an_existing_issue_step(1), "**Make this change (Recommended)**")
    assert "a routing choice" in s, s
    assert "**Change it**" in s and "posted" in s and "word for word" in s and "tagged" in s, s
    assert "request" in s.split("**Change it**", 1)[1], s
    # start's decision questions name only the edit's batch, not its questions.
    intro = _start_questions_intro()
    assert "the questions of **Edit the spec first**" not in intro
    s = _sentence(intro, "**Add to an existing issue**")
    assert "the edit's batch" in s, s


def test_add_to_an_existing_issue_steps_run_in_section_8_s_order():
    # Round 1, finding 14: request and yes, then the round, then the batch, the
    # one read and the save, one step after another.
    one, two, three = (_add_to_an_existing_issue_step(n) for n in (1, 2, 3))
    _in_order(one, "post their request", "**Make this change (Recommended)**")
    assert two.startswith("Edit it on yes"), two
    _in_order(two, "body as published before the edit is saved", "another planning round")
    for later in ("batch", "one read"):
        assert later not in two, later
    s = _sentence(three, "one batch")
    assert "three kinds" in s and "after its round" in s and "before it is saved" in s, s
    assert "checked before it's asked" in s and "tagged" in s, s
    _in_order(three, "one batch", "the one read", "change them the same way")
    assert "(`review-panel` §8, **An edit after publishing**)" in three


def test_add_to_an_existing_issue_saves_the_edit_after_the_one_read():
    # Round 1, finding 15: the save comes after all three, so "saved before its
    # round, its batch and the one read" fails.
    s = _sentence(_add_to_an_existing_issue_step(3), "is saved after")
    after = s.split("is saved after", 1)[1]
    _in_order(after, "its round", "its batch", "the one read")


# --- closing an open finding: its owner's question waits for the batch ----------


def _closing() -> str:
    return _bullet(_spec_step_3(), "Closing an open finding")


def test_closing_an_open_finding_asks_the_owner_s_question_in_the_edit_s_batch():
    # Round 1, finding 6: §8's edit asks no decision question before its round,
    # so an open finding's question that is the owner's goes in its batch.
    s = _sentence(_closing(), "When the question is the owner's")
    assert "the edit's batch" in s and "after its round" in s, s
    assert "comes first" not in s and "the edit follows it" not in s, s
    # The batch's answer is read after it: by the one read, or under its safety
    # rules by the round after the batch.
    assert "the one read after the batch" in s, s
    assert "under its safety rules" in s and "the round after the batch" in s, s
    # The other side: a finding that isn't the owner's question still closes
    # once the edit's one round confirms it.
    first = _sentence(_closing(), "An open finding is closed by an edit")
    assert "once the edit's one round confirms it" in first, first


def test_section_8_closes_an_owner_s_question_after_the_edit_s_batch_as_start_does():
    s = _sentence(_planning_para("Open findings."), "A finding is closed by an edit")
    assert "once the edit's one round (for a spec under its safety rules, its rounds) confirms it" in s, s
    assert "question is the owner's" in s and "the edit's batch" in s, s
    assert "the one read after the batch" in s, s


def test_start_s_two_places_give_an_edit_under_its_safety_rules_its_batch_with_each_round():
    # Round 1, finding 12: as §8 says, the request's questions among them.
    for where, s in {
        "Edit the spec first": _sentence(_edit_the_spec_first(), "one batch"),
        "Add to an existing issue": _sentence(_add_to_an_existing_issue_step(3), "one batch"),
    }.items():
        assert "under its safety rules, with each round that raises one" in s, where
        assert "its request's counting as its first round's" in s, where
        assert "before the next round" in s, where
        # The rest still get one batch, after the round, before the save.
        assert "after its round" in s and "before it is saved" in s, where


# --- the flow --------------------------------------------------------------------


def test_the_flow_names_an_edit_s_batch_among_its_decision_questions():
    s = _sentence(_flow_questions_intro(), "posted as the owner's")
    assert "**Edit the spec first**" in s and "**Add to an existing issue**" in s, s
    assert "the batch of an edit after publishing" in s, s
    assert "after its round" in s and "before it is saved" in s, s


def test_the_flow_posts_an_edit_s_request_and_batch_on_the_spec_s_issue():
    s = _sentence(_flow_bullet("Each round"), "spec's issue")
    assert "an edit's request and its batch" in s, s


# --- all four agree --------------------------------------------------------------


def test_section_8_start_and_the_flow_agree_on_when_the_edit_asks():
    places = {
        "§8": _sentence(_edit(), "one batch"),
        "Edit the spec first": _sentence(_edit_the_spec_first(), "one batch"),
        "Add to an existing issue": _sentence(_add_to_an_existing_issue(), "one batch"),
        "flow": _sentence(_flow_questions_intro(), "posted as the owner's"),
    }
    for where, s in places.items():
        assert "batch" in s, where
        if where != "flow":
            assert "three kinds" in s, where
        if where != "§8":
            assert "after its round" in s, where
    # §8 asks it in the sentence after the one that runs the round.
    sentences = _sentences(_edit())
    ran = sentences.index(_sentence(_edit(), "run its round"))
    assert sentences[ran + 1] == places["§8"], sentences[ran + 1]
    # Each start place and the flow say it comes before the save; §8 orders the save last.
    for where in ("Edit the spec first", "Add to an existing issue", "flow"):
        assert "before it is saved" in places[where], where


# --- the changelog ---------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#966")
    for words in ("edit after publishing", "batch", "answer 8"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_edit_batch.py" in note
