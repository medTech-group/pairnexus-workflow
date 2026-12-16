"""#968 (spec #956, "The batch"; answers 10 and 30): a map decision, and a spec
session's ADR, glossary or architecture pull request (flow §2 item 7), ask once.
Their fixes' questions of the three kinds wait for one batch before the pull
request is offered, checked before it's asked and offering **Leave them open**;
the other questions are "Decided for you" lines in the pull request's body (for
a map decision in its resolution comment too), numbered as a spec's are and
naming the issue of the answer they replace; then one read of the pull request's
changes since its last round, asking nothing, with no record. It replaces
#1009's re-read of a pull request's last question rounds whole.

Each test reads one part of `review-panel` §8, `start` or the flow with
`tests/kit_text.py`'s shared readers and checks what it requires, not its
wording (seam 1)."""

from changelog_notes import entry
from kit_text import (
    _between,
    _flatten,
    _flow_bullet,
    _in_order,
    _map_decision,
    _planning,
    _planning_para,
    _read,
    _sentence,
    START,
)

ONE_READ = "A pull request's one read."


def _one_read() -> str:
    return _planning_para(ONE_READ)


def _spec_step_4() -> str:
    """`start`'s Spec path, step 4 (commit what the session wrote), flattened."""
    return _flatten(_between(_read(START), "4. **Commit what the session wrote,**", "\n5. **Build in a fresh session.**"))


# --- §8 Fixes: one batch before the pull request is offered -------------------


def test_fixes_sends_a_pull_request_s_three_kinds_to_one_batch_before_it_is_offered():
    s = _sentence(_planning_para("Fixes:"), "**the batch**")
    assert "a planning pull request" in s, s
    assert "after the last round" in s and "before the spec is published or the pull request offered" in s, s


def test_the_batch_is_checked_before_it_is_asked_and_offers_leave_them_open():
    # The rule is the batch's, whoever's batch it is: a pull request's included.
    s = _sentence(_planning_para("Fixes:"), "**Before each question round**")
    assert "The batch" in s and "waits for its check" in s and "**Leave them open**" in s, s


def test_a_pull_request_s_waiting_findings_are_listed_below_its_round_s_result_line():
    # A pull request isn't opened until its rounds are over, so a session that
    # stops before the batch keeps them only on GitHub, below the result line.
    s = _sentence(_planning_para("Fixes:"), "waiting for the owner")
    assert "below its result line" in s and "a draft's result line" not in s, s
    s = _sentence(_planning_para("The count across sessions."), "below its line")
    assert s.startswith("A round's result also lists"), s


def test_a_session_that_carries_on_a_pull_request_asks_its_batch_before_offering_it():
    s = _sentence(_planning_para("The count across sessions."), "no posted question round names")
    assert "before publishing or offering the pull request" in s, s
    # Round 1, finding 2: as **Fixes** says, a spec's is an open finding and a
    # pull request's is listed open in its body, never an open finding.
    assert "it is an open finding (**Open findings**) for a spec" in s, s
    assert "for a pull request it is listed open in its body (**Fixes**)" in s, s
    assert "for a pull request listed open" not in s, s


def test_a_pull_request_s_batch_question_left_open_goes_in_its_body_and_a_resolution_comment():
    s = _sentence(_planning_para("Fixes:"), "A pull request's batch question left open")
    assert "listed in its body, marked open" in s, s
    assert "for a map decision in its resolution comment too" in s, s
    # Sensitive data is left out there, as in every place a batch question goes.
    assert "`profile.md`" in s and "left out and marked as left out" in s, s
    # A spec's stays an open finding.
    assert "a spec's is an open finding (**Open findings**)" in s, s


# --- §8 Decided for you: a pull request's lines --------------------------------


def test_a_pull_request_s_lines_go_in_its_body_and_a_map_decision_s_resolution_comment():
    s = _sentence(_planning_para("Decided for you."), "for a pull request")
    assert "the lines go in its body" in s and "for a map decision in its resolution comment too" in s, s


def test_they_are_numbered_as_a_spec_s_are():
    s = _sentence(_planning_para("Decided for you."), "numbered on from")
    assert "`- **Dn.** …`" in s and "so no two lines share a number" in s, s
    # A spec session's pull request numbers on from the spec's; a map decision's from its own.
    assert "its pull request's body" in s and "or the map decision" in s, s


def test_a_line_in_a_pull_request_or_a_resolution_comment_names_the_issue_of_the_answer_it_replaces():
    # Answer 30: "replaces #n's answer N", a form #745 ties.
    s = _sentence(_planning_para("Decided for you."), "replaces answer 4")
    assert "in a pull request's body or a resolution comment with its issue" in s, s
    assert '("replaces #12\'s answer 4")' in s, s
    assert "stands unless the owner objects" in s, s


def test_a_pull_request_s_lines_reach_each_later_round_and_its_one_read():
    s = _sentence(_planning_para("Decided for you."), "`answers.md`")
    assert "each later round" in s and "its one read" in s and "**The inputs**" in s, s
    # **The inputs**' `answers.md` takes them from the pull request's body.
    s = _sentence(_planning_para("The inputs,"), '"Decided for you" lines kept outside')
    assert "a planning pull request's body" in s, s
    # And the one read's `answers.md` names them.
    s = _sentence(_one_read(), "`answers.md`")
    assert 'the "Decided for you" lines in its body' in s, s


def test_sensitive_data_is_left_out_of_a_pull_request_s_body_and_a_resolution_comment():
    s = _sentence(_planning_para("Decided for you."), "Sensitive data")
    assert "a pull request's body and a resolution comment" in s, s
    assert "`profile.md`" in s and "marked as left out" in s, s


# --- §8: the one read, which replaces #1009's re-read whole ----------------------


def test_one_read_reads_what_changed_since_the_last_round_and_asks_nothing():
    s = _sentence(_one_read(), "reads once")
    assert "Before it's offered" in s and "`planning-checker`" in s, s
    assert "since the commit the last round covered" in s and "asks nothing" in s, s
    # What changed: the last round's fixes, the new lines and the batch's answers.
    p = _one_read()
    for part in ("that round's fixes", '"Decided for you" lines', "what the batch's answers changed"):
        assert part in p, part


def test_one_read_covers_both_kinds_of_planning_pull_request():
    s = _sentence(_one_read(), "changes after its last round")
    assert "a map decision's" in s and "a spec session's" in s, s


def test_one_read_gets_the_owner_s_request_tagged_and_the_batch_s_post():
    s = _sentence(_one_read(), "`answers.md`")
    assert "the batch's post" in s and "**the owner's own words**" in s, s
    assert "`since.patch`" in s and "<last>" in s and "-pr-after/" in s, s
    # Never a re-read's directory.
    assert "-reread-" not in _one_read()


def test_one_read_has_no_record():
    s = _sentence(_one_read(), "no record")
    assert "isn't a planning round" in s, s
    assert "review-record" not in _one_read()


def test_the_one_read_s_comment_is_posted_even_when_it_found_nothing():
    # Round 1, finding 8 (a): with no post, a session that carries on, which
    # looks for one, would run the read again.
    s = _sentence(_one_read(), "**fix** findings")
    assert 'in one comment headed "One read"' in s, s
    assert 'even when it found nothing ("nothing found")' in s, s


def test_a_session_that_carries_on_looks_for_the_batch_s_post_only_where_there_is_one():
    # Round 1, finding 8 (b): with no finding ever waiting there is no batch,
    # and the last round's result line is what the "One read" post follows.
    s = _sentence(_one_read(), "carries on")
    assert "the last round's result line and the batch's post, if there is one" in s, s


def test_a_new_decided_for_you_line_or_a_batch_alone_still_gets_the_read():
    # Round 1, finding 11: the last round's fix keeps the ADR's text and adds
    # only a D-line to the body, so no file changed since that commit. The
    # D-line (or a batch asked) is a change, and gets the read.
    s = _sentence(_one_read(), "there is no read")
    assert 'neither a file nor a "Decided for you" line in its body' in s, s
    assert "and no batch asked" in s, s
    # The case still skipped: nothing of these changed since that commit.
    assert s.startswith("With nothing changed since that commit"), s


def test_the_last_question_rounds_paragraph_is_gone():
    # #1009's paragraph is replaced whole: no question round follows a pull request's last round but the batch.
    assert "**A pull request's last question rounds" not in _planning()
    s = _sentence(_planning_para("Before each question round:"), "never repeated")
    assert f"**{ONE_READ.rstrip('.')}**" in s and "last question rounds" not in s, s


# --- start's Map step 4 and Spec step 4 ------------------------------------------


def test_map_step_4_asks_its_pull_request_s_three_kinds_in_one_batch():
    s = _sentence(_map_decision(), "waits for one batch")
    assert "three kinds" in s and "after the last round" in s and "before the pull request is offered" in s, s
    assert "checked before it's asked" in s and "**Leave them open**" in s, s
    assert "left open or unanswered goes in the pull request's body, marked open, and in the resolution comment" in s, s


def test_map_step_4_writes_the_rest_as_lines_in_the_body_and_the_resolution_comment():
    s = _sentence(_map_decision(), '"Decided for you" line')
    assert "the pull request's body and the resolution comment" in s, s
    assert "numbered on as a spec's are" in s and "replaces #12's answer 4" in s, s
    assert "`profile.md`" in s and "left out of both and marked as left out" in s, s


def test_map_step_4_ends_with_the_one_read_before_the_pull_request_is_offered():
    s = _sentence(_map_decision(), f"**{ONE_READ.rstrip('.')}**")
    assert "`planning-checker` reads once" in s and "asking nothing" in s and "no record" in s, s
    _in_order(_map_decision(), "until a round is clean", "waits for one batch", '"Decided for you" line',
              f"**{ONE_READ.rstrip('.')}**", "pull request offered")


def test_the_spec_step_4_reader_ends_at_step_4():
    # Round 1, finding 1: step 5 follows step 4 with no blank line, so a split
    # at the first blank line read step 5 too.
    step = _spec_step_4()
    assert step.startswith("as flow §2 says."), step[:80]
    assert step.endswith('post the spec\'s "Planning counts" on its issue ("Decision questions", above).'), step[-120:]
    assert "Build in a fresh session" not in step, step[-200:]


def test_spec_step_4_s_pull_request_asks_once_as_a_map_decision_s_does():
    s = _sentence(_spec_step_4(), "asks once")
    assert "one batch" in s and "one read" in s and '"Map", step 4' in s, s


# --- the flow's list of the reads that stay --------------------------------------


def test_the_flow_s_reads_that_stay_name_one_read_for_a_spec_or_a_pull_request():
    s = _sentence(_flow_bullet("Not the planning review."), "The reads that stay")
    assert "the one read after the last round, a spec's or a pull request's, which asks nothing" in s, s
    assert "re-read of its last question rounds" not in s, s
    # Round 1, findings 7 and 12: a pull request's one read has no record
    # (§8, **A pull request's one read**), so only a spec's posts a spec record.
    assert "only a spec's one read posts a spec record" in s, s
    assert "only the last posts" not in s, s


def test_the_flow_lists_a_pull_request_s_batch_question_left_open_in_its_body():
    s = _sentence(_flow_bullet("What's left"), "batch question left open")
    # Round 1, finding 2: an open finding for a spec only, as §8 **Fixes** says.
    assert "is an open finding instead (`review-panel` §8, **Open findings**) for a spec" in s, s
    assert "for a pull request it is listed open in its body (§8, **Fixes**)" in s, s
    assert "for a pull request listed open" not in s, s


# --- the changelog -----------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#968")
    for words in ("batch", "one read", "pull request", "Decided for you", "#1009"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_pull_request_asks_once.py" in note
