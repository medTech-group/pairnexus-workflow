"""#914: a later session can tell how many planning rounds an unpublished draft (or a
planning pull request not yet opened) has had, so the life limit of #897 holds across
sessions and each round's record carries the right number. Read as a text contract on
`review-panel` §8 and the guided start's Spec step, by bold lead with
`tests/kit_text.py`'s helpers: each test checks what a part says, not its exact wording."""

from changelog_notes import entry, since_0110
from kit_text import _between, _flatten, _lead as _lead_in, _planning, _read

START = "skills/start/SKILL.md"
MERGE_CHECK = "skills/merge-check/SKILL.md"
COUNT = "The count across sessions."
UNCONDITIONAL = (
    "A result line also carries every safety rule that round's reviewers named, "
    "whether or not the draft has the line yet"
)


def _lead(name: str) -> str:
    """§8's paragraph (with its list) that opens with the bold `name`, flattened."""
    return _flatten(_lead_in(_planning(), name))


def _count() -> str:
    return _lead(COUNT)


# --- §8: where the count is kept ----------------------------------------------


def test_section_8_says_the_count_is_kept_on_github_not_in_tmp():
    count = _count()
    # Why: the records wait in /tmp, which a later session can't see.
    assert "`/tmp`" in count and "later session" in count
    # A line when each round starts, then its result once its record is written.
    assert "Planning round <n> of the draft: started" in count
    assert "Once its `record.md` is written" in count
    assert "`clean` (or `not clean`) in place of `started`" in count


def test_the_line_goes_where_that_document_s_question_rounds_go():
    count = _count()
    # A spec's draft: the item's issue, or the map naming its Destination item.
    assert "the item's issue" in count
    assert "a comment on the map naming it" in count
    # A pull request: the decision ticket, or the spec's issue for a spec session's.
    assert "the decision ticket" in count
    assert "the spec's issue" in count
    assert "of the pull request" in count
    # It isn't an answer: the reviewers' `answers.md` never takes it.
    assert "`answers.md`" in count


def test_a_pull_request_s_lines_name_no_branch():
    """A later session may carry the commits on to a branch of its own: its lines
    are found by the issue, never by a branch, and an earlier pull request's
    lines on that issue aren't its own."""
    count = _count()
    assert "<branch>" not in count
    assert "whatever branch it will open from" in count
    assert "lines posted before an earlier planning pull request from that issue opened aren't its own" in count


def test_a_later_session_goes_on_from_the_last_line_never_from_1():
    count = _count()
    assert "picks up an unpublished draft or a pull request not yet opened" in count
    assert "an account with write access" in count
    assert "that number plus one, never 1" in count
    # At the limit, it runs none.
    assert "at the limit it runs none" in count
    # With no line and no sign of a round, the draft has had none.
    assert "has had none" in count


def test_planning_review():
    count = _count()
    assert (
        "It counts only posts by an account with write access: these lines, the "
        "`count not found` line, and any post that shows a round ran." in count
    )


def test_no_round_runs_until_its_started_line_is_posted():
    """A round counts from the moment it starts, so a round whose result was never
    posted (a failed post, a lost container) still counts toward the limit."""
    count = _count()
    assert "Before a round's reviewers start, post `Planning round <n> of the draft: started`" in count
    assert "no round runs until its `started` line is posted" in count
    assert "goes on from the highest `started` line" in count
    assert "A round with a `started` line and no result counts as run and not clean" in count


def test_only_github_posts_show_a_round_ran_never_a_handover():
    """A handover is chat, never seen by a later session: it can't be a sign."""
    count = _count()
    assert "handover naming a planning round" not in count
    assert "couldn't be posted" not in count


# --- §8: when the count can't be found ----------------------------------------


def test_a_session_that_can_t_find_the_count_runs_no_round_past_the_limit():
    count = _count()
    cant = count.split("When it can't find the count", 1)
    assert len(cant) == 2, "says what happens when it can't find the count"
    cant = cant[1]
    # It runs no round: the limit is taken as reached.
    assert "it runs no round" in cant and "takes the limit as reached" in cant
    # When that is: a number skipped, or a round shown by another post.
    assert "skip a number" in cant
    assert "a round ran that no line names" in cant
    # What it does instead: its own line, then on as after a last round.
    assert "count not found, no further round" in cant
    assert "as after a last round" in cant
    assert "named in the handover" in cant
    assert "the count wasn't found" in cant


def test_a_spec_under_its_safety_rules_with_its_count_lost_goes_on_as_rounds_says_after_five():
    """Such a spec has no limit to reach (**Rounds**): with its count lost, it goes on as
    after five rounds. #938, pass 2, finding 1: it asked the owner before any further
    round, even after a round that first names a rule, where **Rounds** runs the next
    round so a published spec never carries a choice after one. It now points to
    **Rounds**, which says when the question is asked."""
    cant = _count().split("When it can't find the count", 1)[1]
    assert "**A spec under its safety rules**" in cant
    assert "it posts no such line, and goes on as **Rounds** says after five rounds" in cant
    # The case it still refuses: an ask after a round that first names a rule.
    assert "before any further round asks the owner" not in cant
    rounds = _lead("Rounds:")
    assert "It is never asked after a round that first names a rule: the next round runs." in rounds
    # The case it lets through: the question after a round that isn't clean.
    assert "that weren't clean, the session asks the owner one question" in rounds
    assert "asked again after each further round that isn't clean." in rounds


def test_the_one_round_under_the_new_rule_posts_its_line_and_none_follows():
    count = _count()
    assert "the one round under the new rule" in count
    assert "no round follows it" in count


def test_rounds_point_a_later_session_to_the_count():
    rounds = _lead("Rounds:")
    assert f"**{COUNT[:-1]}**" in rounds


def test_a_last_round_s_lost_findings_hold_every_ticket():
    """Round 3 not clean, its findings in an earlier session's lost `/tmp`: the
    session can't name them, so they stand as one open finding that touches no
    criterion, which holds all the spec's tickets (**Open findings**). The same
    when the count isn't found, and the last round's result is unknown."""
    count = _count()
    assert "When the last round wasn't clean, or its result is unknown, and its findings aren't in this session" in count
    assert "as one finding that touches no criterion" in count


def test_a_last_round_s_lost_findings_get_one_round_and_no_more():
    """No edit fixes findings nobody can read. Closed only by a round with no finding
    of the six kinds, the entry got round after round on the same body, each past the
    limit. It gets one round, outside the limit, offered and never run unasked: its
    record closes the entry, clean or not, and what it finds is listed by name."""
    count = _count()
    lost = _between(count, "as one finding that touches no criterion", "For a pull request, its body")
    # The case let through: one round, outside the limit, run only when asked.
    assert "the one round on lost findings" in lost
    assert "never run unasked" in lost
    assert "Its record, clean or not, closes that finding" in lost
    assert "listed by name" in lost
    assert "the one round on lost findings" in _lead("Rounds:")
    # The case still refused: a second round on the same entry.
    assert "no round follows it" in lost
    assert "an edit's round with no finding of the six kinds closes" not in count


SAFETY_ROUNDS = "unless the spec is under its safety rules or that round first names a rule"


def _start_lost() -> str:
    text = _flatten(_read(START))
    closing = _between(text, "- **Closing an open finding**", " - **An edit's round holds tickets too.**")
    return closing.split("The finding for a last round's lost findings", 1)[1]


def test_the_one_round_on_lost_findings_keeps_a_safety_rule_s_rounds():
    """A spec under its safety rules gets rounds until one has no finding of the six
    kinds, and a rule a clean round first names sends the spec to one more round
    that reads against it (**Rounds**): the one round on lost findings has no round
    after it only when neither holds, in §8 and in the guided start alike."""
    lost = _between(_count(), "as one finding that touches no criterion", "For a pull request, its body")
    start = _start_lost()
    for text in (lost, start):
        # The case let through: its rounds go on as **Rounds** says.
        assert SAFETY_ROUNDS in text
        assert "its rounds go on as" in text and "**Rounds** says" in text
    # The case still refused: any other spec gets no round after it.
    assert "no round follows it" in lost
    assert "no round after it" in start


def test_the_one_round_on_lost_findings_holds_tickets_when_it_first_names_a_rule():
    """Closing the entry takes its "Open:" line out of each ticket: when that round,
    or the read after it, first names a rule, every ticket not claimed or built must
    carry the safety rules' hold first, or it becomes ready before the round that
    reads against the rule (§8, **Rounds**). In §8 and in the guided start alike."""
    lost = _between(_count(), "as one finding that touches no criterion", "For a pull request, its body")
    start = _start_lost()
    for text in (lost, start):
        closes = text[text.index("Its record, clean or not, closes") :]
        # The case let through: a round and its read that name no rule close it.
        assert "once the one read after it is recorded" in closes
        # The case still refused: tickets freed before the safety rules' rounds.
        assert "when either first names a rule" in closes
        assert "each ticket not claimed or built" in closes
    assert "first gets \"Open: spec #<spec>'s planning review under its safety rules\"" in start
    assert "**A spec under its safety rules**" in lost


def test_the_one_round_on_lost_findings_lists_its_findings_before_its_record():
    """A record posted before its findings are listed (a lost container between the
    two) would close the entry with nothing listed, releasing every ticket: what
    the round leaves open is listed first, in §8 and in the guided start alike."""
    lost = _between(_count(), "as one finding that touches no criterion", "For a pull request, its body")
    start = _start_lost()
    assert "listed by name (**Open findings**) before its record is posted" in lost
    assert "added by name before its record is posted" in start
    for text in (lost, start):
        listed = text.index("before its record is posted")
        assert listed < text.index("Its record, clean or not, closes")


READ_LISTED = "and what the one read after it finds wrong before the read's record is"


def test_the_one_read_after_the_one_round_lists_its_findings_before_its_record():
    """The one read on that round's fixes finds a fix wrong, its record is posted,
    and the session ends before the finding is listed: a later session sees both
    records and closes the entry, releasing a ticket the finding touches. What the
    read finds wrong is listed first too, in §8 and in the guided start alike."""
    lost = _between(_count(), "as one finding that touches no criterion", "For a pull request, its body")
    start = _start_lost()
    for text in (lost, start):
        assert READ_LISTED in text
        assert text.index(READ_LISTED) < text.index("Its record, clean or not, closes")


def test_a_pull_request_s_body_names_a_last_round_s_lost_findings():
    """A pull request has no "Open findings" comment: its body tells the owner, who
    merges it, that the last round's findings were lost."""
    count = _count()
    assert (
        "For a pull request, its body says the last round wasn't clean (or its result is unknown) "
        "and its findings were lost" in count
    )


def test_the_lines_carry_the_safety_rules_a_draft_touches():
    """A rule named in an earlier session's round is kept by its lines: a later
    session that rewrites the draft takes it back, so the draft stays under its
    safety rules (**Rounds**) and gets no limit taken as reached."""
    count = _count()
    assert 'Once the draft has a "Safety rules this touches:" line, each line carries it' in count
    # A rule a round's reviewers first name goes into the body only with its fixes,
    # after the result line is posted: the result line carries it all the same, in
    # a sentence of its own that the draft's line is no condition of.
    assert UNCONDITIONAL in count
    assert "a result line also every safety rule" not in count
    assert "A later session that reads either writes them into the body" in count
    assert "the draft is under its safety rules" in count


CHECKER_RULE = "A rule a `planning-checker` read first names is posted there at once, on a line of its own"


def test_a_rule_a_read_first_names_is_posted_at_once():
    """The one read after the last round names a rule, written only into the draft
    in `/tmp`; the session ends before another line is posted. Only a reviewer's
    naming reached a line, so a later session never learned of it, and published
    under the standard rounds. Any read's first naming is posted at once, where the
    round lines go, and a later session writes it into the body: in §8 and in the
    guided start alike."""
    count = _count()
    review = _start_review()
    for text in (count, review):
        assert CHECKER_RULE in text
    assert "A later session that reads either writes them into the body" in count
    assert "a session that carries on writes each rule a line names into the body" in review


def test_without_the_last_round_s_copy_there_is_no_one_read():
    """The one read needs `/tmp/plan-check-<issue>-after/round.md`, lost with an
    earlier session: without it there is no one read, and so no record."""
    count = _count()
    assert "Without the last round's copy of `spec.md` (**One read after the last round**), there is no one read" in count
    assert "so the published body has no record" in count
    assert "A spec's published body then has no record" not in count


def test_records_say_an_earlier_session_s_records_are_lost_and_its_lines_stand_for_them():
    count = _count()
    assert "lost with its `/tmp`" in count
    assert "their lines stand for them" in count


OPENED = "An opened planning pull request goes on counting by these lines"
NO_REVIEW = "`merge-check`'s `no_review` on it runs no round past the limit"


def test_an_opened_planning_pull_request_keeps_counting_by_its_lines():
    """Rounds 1 to 3 ran before it opened, their records lost with an earlier
    session's `/tmp`: it opens with no round record, and `merge-check` says
    `no_review`. Counting its own records (none) would give it a round 1, its 4th.
    Its issue's lines still count, after it opens, in §8 and in the guided start."""
    count = _count()
    step = _between(_flatten(_read(START)), "4. **Commit what the session wrote,**", "5. **Build in a fresh session.**")
    for text in (count, step):
        # The case let through: the owner merges it on the lines.
        assert "its body names the rounds whose records were lost" in text
        assert "the owner merges it on the lines" in text
        # The case still refused: a round past the limit because it has no record.
        assert NO_REVIEW in text
    assert OPENED in count
    assert "after it opens as well" in step


def test_merge_check_s_no_review_on_a_planning_pull_request_follows_its_lines():
    """`merge-check`'s "Review it now" row is where `no_review` is acted on, and the
    guided start's "A PR waiting for them" leads there: without a word on planning
    pull requests, it ran §6's light review, numbered from 1 (rounds 4 to 6 of a
    document whose rounds 1 to 3 had lost records)."""
    row = _between(_flatten(_read(MERGE_CHECK)), '| `review` | **"Review it now"** |', "| `update_branch` |")
    assert "A planning pull request (`review-panel` §8" in row
    assert "never gets the light review, whatever this row says" in row
    # The case let through: §8's rounds, numbered on from its issue's lines.
    assert "numbered on from the highest `started` line among the `of the pull request` lines on its issue, never from 1" in row
    # The case still refused: a round past the limit, or with the count not found.
    assert "at the limit, or when the count can't be found, it gets none" in row
    assert "the owner merges it on the lines" in row
    # Step 3 gives each reason's `fix` as it is, and `no_review`'s says "Review it now":
    # at the limit, the row says what is said in its place.
    assert "offer no review, and in place of `no_review`'s fix, say the owner merges it on the lines" in row
    note = _flatten(entry("#914", since_0110()))
    assert "`merge-check` never gives an opened planning pull request with no review record the light review" in note
    assert "with none at the limit or when the count can't be found: the owner then merges it on the lines" in note


# --- the guided start's Spec step says the same ---------------------------------


def _start_review() -> str:
    text = _flatten(_read(START))
    return _between(text, "- Review the draft before publishing it:", " - **Safety rules this touches.**")


def test_start_s_spec_step_posts_each_round_s_line():
    review = _start_review()
    assert "Planning round <n> of the draft" in review
    assert "the item's issue" in review
    # A map's Destination item has no issue: the same place §8 names.
    assert "a comment on the map naming it" in review
    assert f"**{COUNT[:-1]}**" in review


def test_planning_review_in_start_and_the_changelog():
    rule = "goes on from the highest `started` line posted by an account with write access, never from 1"
    review = _start_review()
    note = _flatten(entry("#914", since_0110()))
    assert rule in review and rule in note
    assert "the last line posted" not in review and "the last line posted" not in note


def test_start_s_spec_step_runs_no_round_before_its_started_line():
    review = _start_review()
    assert "`started`" in review
    assert "no round runs until its `started` line is posted" in review


def test_start_s_spec_step_s_lines_carry_the_safety_rules():
    review = _start_review()
    assert 'each line carries the draft\'s "Safety rules this touches:" line' in review
    assert UNCONDITIONAL in review
    assert "a result line also every safety rule" not in review


def test_start_s_spec_step_runs_no_round_when_the_count_can_t_be_found():
    review = _start_review()
    assert "can't find the count" in review
    assert "runs no round" in review
    assert "as after a last round" in review


def test_start_s_spec_step_points_a_safety_rule_spec_with_its_count_lost_to_section_8():
    """#938, pass 2, finding 1: "(a spec under its safety rules asks the owner first)"
    asked even after a round that first names a rule. It points to §8 instead."""
    review = _start_review()
    assert "(a spec under its safety rules excepted: §8, **The count across sessions**)" in review
    assert "asks the owner first" not in review


def test_start_s_spec_step_counts_its_pull_request_s_rounds():
    """A spec session's ADR or glossary pull request not yet opened: a later session
    carrying on step 4 ("Carry on" finishes it there) finds the count where §8 says,
    and goes on from it, never from 1."""
    text = _flatten(_read(START))
    step = _between(text, "4. **Commit what the session wrote,**", "5. **Build in a fresh session.**")
    assert f"**{COUNT[:-1]}**" in step
    assert "`of the pull request` lines on the spec's issue" in step
    assert "the highest `started` line" in step
    assert "no round at the limit or when the count can't be found" in step


def test_start_s_open_findings_lists_a_last_round_s_lost_findings():
    """Round 3 not clean, its findings lost with an earlier session: the guided start
    lists that as §8 does, so the spec's tickets wait."""
    text = _flatten(_read(START))
    listing = _between(text, "- **Open findings.**", " - Publish the reviewed text as is")
    assert "its findings were lost with an earlier session" in listing
    assert "one finding that touches no criterion" in listing


def test_start_closes_a_last_round_s_lost_findings_with_a_round():
    """No edit can fix findings nobody can read: one round on the spec's current body
    closes that entry, clean or not, and no round follows it. Any other open finding
    is still closed only by an edit that fixes it."""
    text = _flatten(_read(START))
    closing = _between(text, "- **Closing an open finding**", " - **An edit's round holds tickets too.**")
    lost = closing.split("The finding for a last round's lost findings", 1)
    assert len(lost) == 2, "says how the entry for a last round's lost findings closes"
    lost = lost[1]
    # What it gives in place of a kind and quoted lines.
    assert "in place of a kind and quoted lines" in lost
    assert "its findings were lost" in lost
    # The case let through: one round, offered, never run unasked, whose record
    # closes the entry clean or not, its findings listed by name.
    assert "a session that finds it offers the one round on lost findings" in lost
    assert "never run unasked" in lost
    assert "Its record, clean or not, closes it" in lost
    assert "by name" in lost
    # The case still refused: a second round on the same entry, run until one is clean.
    assert "no round after it" in lost
    assert "a round with no finding of the six kinds closes it" not in lost
    # The case still refused: any other finding closes only by an edit that fixes it.
    assert "An open finding is closed by an edit to the spec that fixes it" in closing


# --- the changelog -------------------------------------------------------------


def test_the_changelog_notes_it_under_unreleased():
    note = _flatten(entry("#914", since_0110()))
    assert "Planning round <n> of the draft" in note
    assert "never from 1" in note
    assert "tests/test_planning_round_count.py" in note


def test_the_changelog_sends_a_safety_rule_spec_with_its_count_lost_to_rounds():
    """#938, pass 3, finding 1: the note said a spec under its safety rules with its
    count not found "asks the owner first", even after a round that first names a
    rule. It says what §8 says now."""
    note = _flatten(entry("#914", since_0110()))
    assert "a spec under its safety rules goes on as **Rounds** says after five rounds" in note
    assert "asks the owner first" not in note


def test_the_changelog_says_when_the_one_round_on_lost_findings_closes_it():
    """The note said the round's record closes the finding, clean or not: tickets
    released before the one read after it, or before the safety rules' hold when
    either first names a rule. It says what §8 says."""
    note = _flatten(entry("#914", since_0110()))
    closes = note[note.index("closes that finding") :]
    assert "once the one read after it is recorded" in closes
    assert "when either first names a rule, each ticket not claimed or built is held first" in closes
    assert "what the one read after it finds wrong" in note
