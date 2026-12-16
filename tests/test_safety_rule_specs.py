"""#899 (ADR 0003, item 4): a spec that touches one of the project's safety
rules is read whole against it every round, until none blocks. The kit's text:
`review-panel` §8, `agents/planning-checker.md`, the guided start's Spec path
and `docs/flow.md`'s "Decision questions", read by heading and bold lead as
`tests/test_planning_six_kinds.py` reads them: each test checks what a part
says, not its exact wording."""

import re

from changelog_notes import entry
from test_planning_six_kinds import _between, _brief, _flatten, _lead as _lead_in, _planning, _read

CHECKER = "agents/planning-checker.md"
START = "skills/start/SKILL.md"
FLOW = "docs/flow.md"
LINE = '"Safety rules this touches:"'
EXAMPLE = "a notes app that must never show one person's notes to another"


def _lead(name: str) -> str:
    """§8's paragraph (with its list) that opens with the bold `name`, flattened."""
    return _flatten(_lead_in(_planning(), name))


def _checker_section(name: str) -> str:
    text = _read(CHECKER)
    assert f"\n## {name}\n" in text, f"the checker has ## {name}"
    return _flatten(text.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0])


def _spec_path() -> str:
    """`start`'s Spec path, steps 2 and 3, flattened."""
    return _flatten(_between(_read(START), "2. **The spec.**", "\n4. **Commit what the session wrote,**"))


def _bullet(text: str, lead: str) -> str:
    start = f"- **{lead}"
    assert text.count(start) == 1, f"one bullet opens with **{lead}"
    return text.split(start, 1)[1].split(" - **", 1)[0]


# --- naming it: the checker and both briefs -----------------------------------------


def test_the_checker_reports_a_safety_rule_the_document_touches_with_the_rule_quoted():
    s = _checker_section("The project's safety rules")
    assert "changes behaviour one of the project's safety rules covers" in s
    assert "the rule quoted" in s and "its file" in s
    assert "Whatever the read" in s
    # Not one of its four kinds: no kind and no mark.
    assert "not a finding" in s and "no kind or mark" in s
    # Which rules, in §8's words.
    assert "list under a heading that names safety, security or what must not break" in s
    assert "`profile.md`'s sensitive-data and secrets sections" in s
    assert "A rule listed elsewhere is not one, however firmly it is written, and a project that lists none has none" in s
    # The report names them in its own list.
    report = _checker_section("How to report")
    assert '"Safety rules this touches"' in report


def test_the_checker_gets_rules_md_as_a_reviewer_gets_it():
    inputs = _checker_section("Your inputs")
    assert "`rules.md`" in inputs and "as a reviewer gets it" in inputs
    assert "`profile.md`'s sensitive-data and secrets sections" in inputs


def test_both_planning_briefs_report_a_safety_rule_the_document_touches():
    for name in ("Correctness", "Spec"):
        brief = _brief(name)
        assert "reports each of the project's safety rules whose behaviour the document changes" in brief, name
        assert "with the rule quoted" in brief and "**Safety rules this touches**" in brief, name


# --- the line in the spec --------------------------------------------------------


def test_section_8_says_the_line_the_session_writes_and_that_it_stays():
    p = _lead("Safety rules this touches.")
    assert f"under its Further Notes: {LINE}" in p
    assert "each rule's first words and its file" in p
    assert "the session doesn't remove the line, or a rule on it" in p
    assert "says so beside it" in p and "the owner decides" in p
    # Whoever names it: the checks and both reviewers.
    for who in ("the check before each round", "the end check", "either reviewer"):
        assert who in p, who


def test_the_one_example_is_everyday():
    p = _lead("Safety rules this touches.")
    assert EXAMPLE in p
    # The one example: §8 names it once, and the other files point to §8.
    assert _flatten(_read("skills/review-panel/SKILL.md")).count(EXAMPLE) == 1


def test_a_project_that_lists_no_safety_rules_gets_the_standard_rounds():
    p = _lead("Safety rules this touches.")
    assert "A project that lists no safety rules gets none of this: its specs get the standard rounds" in p
    assert "every spec on a project that lists no safety rules, gets the standard rounds" in _lead("Rounds:")


# --- its rounds ----------------------------------------------------------------------


def test_rounds_read_the_whole_document_for_the_named_rules_until_none_blocks():
    r = _lead("Rounds:")
    assert "**A spec under its safety rules**" in r
    assert "every round, the Correctness reviewer also reads the whole document against the named rules, as well as what changed" in r
    assert "its rounds go on past `run.review_rounds` until one has no finding of the six kinds" in r
    assert "A rule first named in a later round is read against from that round on" in r
    # The later round's Correctness brief says it too.
    later = _lead("A later round's briefs,")
    assert "the whole document against each rule on its" in later and LINE in later


def test_the_owner_chooses_after_five_rounds_or_the_profile_s_limit_when_higher():
    r = _lead("Rounds:")
    assert "after five rounds (or `run.review_rounds`, when that is higher)" in r
    assert "one question, on its own" in r
    for option in ("**Another round**", "**Publish with what is open**", "**Stop**"):
        assert option in r, option
    assert "asked again after each further round that isn't clean" in r


def test_a_question_that_touches_the_named_rule_goes_with_its_round():
    # #964: such a spec's whole batch comes with each round that raises one, a question touching a named rule among it.
    f = _lead("Fixes:")
    assert "A spec under its safety rules gets its batch with each round that raises one, before the next round" in f
    assert "since the next round needs the answers" in f


# --- its tickets ---------------------------------------------------------------------


def test_section_8_says_all_its_tickets_wait():
    o = _lead("Open findings.")
    assert "every build ticket of a spec under its safety rules waits" in o
    assert "until a round on its current body has no finding of the six kinds" in o
    assert "After the owner's **Publish with what is open**, while it counts" in o
    assert "they wait until each open finding is closed" in o


def test_start_holds_all_its_tickets_and_says_how_they_are_released():
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert "every build ticket of the spec is held" in b
    assert "`needs-info` in place of `ready-for-agent`" in b and "`## Planning review` section" in b
    assert '"Open:" line naming the spec\'s review' in b
    assert "until a round on its current body has no finding of the six kinds" in b
    assert "When that round is recorded" in b and "`ready-for-agent` in place of `needs-info`" in b
    assert "or once the owner has chosen **Publish with what is open**" in b
    # Step 2 writes the line and runs the rounds.
    two = _bullet(_spec_path(), "Safety rules this touches.")
    assert LINE in two and "Never remove the line" in two
    assert "the owner chooses after five" in two


# --- its edits -----------------------------------------------------------------------


def test_an_edit_to_such_a_spec_gets_rounds_until_none_blocks_with_unbuilt_tickets_held():
    e = _lead("An edit after publishing")
    assert "An edit to a spec under its safety rules gets rounds until one has no finding of the six kinds, not the one round" in e
    assert "its tickets that aren't claimed or built are held meanwhile" in e
    assert "The same holds when an edit's round is the first to name a rule" in e


# --- the changelog ------------------------------------------------------------


def test_the_changelog_has_its_note_under_unreleased():
    note = entry("#899")
    assert "Safety rules this touches:" in note
    assert "tests/test_safety_rule_specs.py" in note


# --- round 1's fixes -------------------------------------------------------------------


def _start_edit_paths() -> dict[str, str]:
    """Each place in `start` that says what an edit to a published spec gets, flattened."""
    text = _read(START)
    flat = _flatten(text)
    return {
        "Edit the spec first": _bullet(flat, "Edit the spec first"),
        "Closing an open finding": _bullet(flat, "Closing an open finding"),
        "An edit's round holds tickets too": _bullet(flat, "An edit's round holds tickets too"),
        "Add to an existing issue": _flatten(
            _between(text, "**Add to an existing issue:**", "\n4. A ticket already built")
        ),
        "a spec to change after it's published": _flatten(
            _between(text, "- **A spec or ticket to change after it's published:**", "removing `ready-for-agent`")
        ),
    }


def test_every_edit_path_in_start_gives_a_spec_under_its_safety_rules_its_rounds():
    # Round 1, findings 7 and 13: an edit's "one round" has the exception wherever start says it.
    for where, part in _start_edit_paths().items():
        assert "under its safety rules" in part, where
        assert "**A spec under its safety rules**" in part, where
    # §8 closes an open finding the same way.
    assert "for a spec under its safety rules, its rounds" in _lead("Open findings.")


def test_the_round_with_the_one_read_after_it_releases_the_tickets_on_the_body_as_published():
    # Round 1, findings 8 and 12: the fixes after the last round change the body; the one read
    # after it, recorded with `--reviewers checker`, carries that round to the body as published.
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert "with the one read after it" in b and "`--reviewers checker`" in b
    assert "counts as a round on its current body" in b
    assert "When that round is recorded (with the one read's record, where there is one" in b
    assert "A ticket written after that is published `ready-for-agent`" in b
    assert "held only by an open finding" in b
    o = _lead("Open findings.")
    assert "that round with the one read after it, on the body as published (its `--reviewers checker` record), counting as one" in o


def test_a_rule_first_named_where_no_round_follows_sends_the_spec_to_one_more_round():
    # Round 1, finding 9: a rule first named by a read after the rounds, or in a round with no
    # finding of the six kinds, is read against by one more round before any ticket is ready.
    r = _lead("Rounds:")
    assert "A rule first named where no round follows that reads the whole document against it" in r
    # #998: a clean round as What blocks gives it, one whose only findings wait for the batch included.
    # #967: the breakdown check has no re-read.
    for read in ("in a clean round (**What blocks**)", "the one read after the last round",
                 "or the breakdown check)"):
        assert read in r, read
    assert "sends the spec to one more round" in r and "before any ticket is ready" in r
    assert "an edit's rounds (**An edit after publishing**)" in r
    # The reads whose result nothing reads again say the exception.
    # #965: **The re-read** is gone; the one read after the last round keeps it.
    assert "a rule it first names excepted (**Rounds**)" in _lead("One read after the last round.")
    assert "\n**The re-read" not in _planning()


def test_every_read_of_the_checker_names_a_rule_and_a_naming_after_the_rounds_gets_a_round():
    # Round 1, finding 14: the checker reports a rule whatever the read, so §8 and start's
    # step 2 take a naming from each of its reads, and one after the last round gets a round.
    reads = ("the check before", "the end check", "the one read after the last round",
             "or the breakdown check)")
    p = _lead("Safety rules this touches.")
    assert "any read of `planning-checker`" in p
    two = _bullet(_spec_path(), "Safety rules this touches.")
    assert "any read of `planning-checker`" in two
    for read in reads:
        assert read in p, read
        assert read in two, read
    assert "sends the spec to one more round before any ticket is ready" in two
    assert "an edit's rounds once it's published (§8, **Rounds**)" in two


def test_the_safety_hold_s_open_line_is_released_by_a_round_and_stop_says_what_it_does():
    # Round 1, finding 15: the hold's "Open:" line names no finding, so no edit closes it.
    (row,) = [l for l in _read(START).splitlines() if l.startswith("| A build ticket held back")]
    assert "**A spec under its safety rules**" in _flatten(row)
    c = _bullet(_spec_path(), "Closing an open finding")
    assert "names no finding: no edit closes it" in c
    assert "by the next round on the spec's current body" in c
    assert "offers that round, run as an edit's rounds are" in c
    # What **Stop** does, in §8 and in start.
    r = _lead("Rounds:")
    assert "**Stop** ends the rounds there: a draft isn't published" in r
    assert "after an edit, its held tickets stay held until a later round on the spec's current body has no finding of the six kinds" in r
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert "**Stop**" in b and "stay held until a later round" in b


# --- round 3's fixes -------------------------------------------------------------------


def test_after_publish_with_what_is_open_the_hold_gives_way_to_the_open_findings():
    # Round 3 kept the safety hold until a round with no finding of the six kinds, after
    # **Publish with what is open** as well. #938 gives the owner's choice its release:
    # each open finding then holds every ticket, and is closed as any open finding is.
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert "the tickets stay held the same way" not in b
    assert "and that round releases them" not in b
    o = _lead("Open findings.")
    assert "they wait the same way" not in o
    assert "and that round releases them" not in o
    assert "All its tickets wait (**Open findings**), whatever the owner chose (`start`, \"Spec\", step 3)" in _lead("Rounds:")


# --- #938: the owner's choice after five rounds -------------------------------------

EITHER = 'no "Open:" line left in either section (`## Breakdown check` or `## Planning review`)'


def test_938_after_publish_with_what_is_open_each_open_finding_holds_every_ticket():
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert (
        "When that round is recorded (with the one read's record, where there is one), or once the owner "
        "has chosen **Publish with what is open**, take that line out of each ticket"
    ) in b
    assert (
        "That choice counts only when posted with the agents' marker by an account with write access, "
        "with no round numbered after the round it follows, and no rule first named in or after it (§8, **Rounds**)."
    ) in b
    assert (
        'After that choice, each ticket gets in its place an "Open:" line for each open finding, whatever '
        "it touches, closed only as **Closing an open finding** says"
    ) in b
    # A ticket is released only with no "Open:" line left, the breakdown check's included.
    assert f"A ticket with {EITHER} gets `ready-for-agent` in place of `needs-info`" in b
    assert "one with no \"Open:\" line left gets" not in b


def test_938_closing_and_settling_release_a_ticket_only_with_no_open_line_in_either_section():
    c = _bullet(_spec_path(), "Closing an open finding")
    assert f"a ticket with {EITHER} gets `ready-for-agent` in place of `needs-info`" in c
    s = _bullet(_spec_path(), "Settling a held-back ticket.")
    assert f"On a ticket with {EITHER}, swap `needs-info` or `needs-triage` for `ready-for-agent`" in s


def test_938_the_owner_s_choice_is_posted_and_read_before_another_round_is_offered():
    r = _lead("Rounds:")
    assert (
        "Each answer is posted with the agents' marker, as `Planning round <n>: the owner chose <choice>`, `<n>` the round "
        "it follows, where that round's result line goes (after an edit, on the spec's issue;"
    ) in r
    assert "with write access, and any round numbered after it, before offering another round" in r
    two = _bullet(_spec_path(), "Safety rules this touches.")
    assert "one question on its own, its answer posted (§8, **Rounds**)" in two
    # The session that finds the hold's line finishes the owner's release, not another round.
    c = _bullet(_spec_path(), "Closing an open finding")
    assert (
        "A session that finds it reads the spec's issue first: with that choice posted there and counting "
        "(**A spec under its safety rules**), it finishes that release; otherwise it offers that round, run as "
        "an edit's rounds are"
    ) in c


def test_938_planning():
    WRITER = "with the agents' marker by an account with write access"
    r = _lead("Rounds:")
    assert "Each answer is posted with the agents' marker, as `Planning round <n>" in r
    assert "A session that carries on reads it, counting only one with that marker from an account with write access," in r
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert f"That choice counts only when posted {WRITER}, with no round numbered" in b
    # Closing points to step 3 for when the choice counts, and says it only there.
    c = _bullet(_spec_path(), "Closing an open finding")
    assert "with that choice posted there and counting (**A spec under its safety rules**), it finishes that release" in c
    assert WRITER not in c


def test_938_a_draft_s_publish_with_what_is_open_goes_on_the_spec_s_issue_too():
    # A draft's result lines go on the item's issue, but the session that carries on
    # after publishing reads the spec's issue (Closing, the carrying-on row).
    r = _lead("Rounds:")
    assert (
        "where that round's result line goes (after an edit, on the spec's issue; a draft's "
        "**Publish with what is open** on the spec's issue too, once it's published)"
    ) in r
    c = _bullet(_spec_path(), "Closing an open finding")
    assert "A session that finds it reads the spec's issue first" in c


def test_938_publish_with_what_is_open_is_posted_once_the_last_round_s_findings_are_listed():
    # A session that finds the choice posted finishes the release from "Open findings", so
    # the choice goes up only once the last round's open findings are there.
    r = _lead("Rounds:")
    assert "Each answer is posted at once" not in r
    assert (
        "It is posted at once, but **Publish with what is open** only once that round's open findings, "
        "with the one read's, are in the spec's \"Open findings\" comment (after an edit, with the edited "
        "body saved). A session that carries on reads it"
    ) in r


def test_938_each_path_has_one_release_and_none_points_back():
    b = _bullet(_spec_path(), "A spec under its safety rules")
    c = _bullet(_spec_path(), "Closing an open finding")
    o = _lead("Open findings.")
    # The hold's line: released by step 3, by a round or by the owner's choice. Closing points there.
    assert (
        "It is released only as **A spec under its safety rules** says, by the next round on the spec's "
        "current body that has no finding of the six kinds or the owner's **Publish with what is open**"
    ) in c
    # The open findings' own lines: released by Closing. Step 3 points there, and Closing
    # never sends them back to step 3.
    assert "closed only as **Closing an open finding** says" in b
    assert c.count("as **A spec under its safety rules** says") == 2  # the edit's rounds, the hold's line
    # §8 gives both waits and points to start for the releases.
    assert (
        "After the owner's **Publish with what is open**, while it counts (`start`, \"Spec\", step 3, "
        "**A spec under its safety rules**), they wait until each open finding is closed, as any open finding is"
    ) in o
    # **Stop** keeps its own release.
    assert "**Stop**" in b and "stay held until a later round" in b


def test_938_the_owner_s_choice_gets_sentences_of_its_own():
    # CONTRIBUTING.md "Writing": short sentences. Round 1 found one of 108 words in step 3,
    # and an 80-word sentence in §8 too long; round 2, the release sentence back at 91.
    b = _bullet(_spec_path(), "A spec under its safety rules")
    o = _lead("Open findings.")
    assert "(`review-panel` §8, **The old-rule read**). That choice counts only when posted" in b
    assert "(§8, **Rounds**). After that choice, each ticket gets" in b
    assert "counting as one. After the owner's **Publish with what is open**, while it counts" in o
    for text in (b, o):
        for s in re.split(r"(?<=[.])\s+(?=[A-Z*\"`])", text):
            assert len(s.split()) <= 75, s


def test_938_a_rule_first_named_after_the_choice_s_round_keeps_the_hold():
    # Round 2: the breakdown check first names a rule after the owner's **Publish with what
    # is open**. §8 sends the spec to one more round before any ticket is ready, so the
    # choice releases the hold only when no rule was first named after the round it follows.
    b = _bullet(_spec_path(), "A spec under its safety rules")
    # The case it lets through: a choice with no later round and no later rule counts.
    assert "with no round numbered after the round it follows, and no rule first named in or after it (§8, **Rounds**)" in b
    assert "or once the owner has chosen **Publish with what is open**, take that line out of each ticket" in b
    # The case it still refuses: a rule named after that round keeps the line until its round.
    c = _bullet(_spec_path(), "Closing an open finding")
    assert "with that choice posted there and counting (**A spec under its safety rules**), it finishes that release; otherwise it offers that round" in c
    r = _lead("Rounds:")
    assert (
        "before any ticket is ready: a round of the draft before it's published, or, once it's published, an "
        "edit's rounds (**An edit after publishing**). All its tickets wait (**Open findings**), whatever the "
        "owner chose (`start`, \"Spec\", step 3)."
    ) in r


def test_938_a_rule_first_named_in_the_choice_s_own_round_keeps_the_hold():
    # Round 3, findings 4 and 6: a rule first named in the round the owner's **Publish with
    # what is open** follows has had no round read the whole document against it, so the
    # choice doesn't count. Step 3 gives when it counts, once; §8 **Rounds** points there.
    b = _bullet(_spec_path(), "A spec under its safety rules")
    # The case it still refuses: a rule first named in that round, or after it.
    assert (
        "That choice counts only when posted with the agents' marker by an account with write access, "
        "with no round numbered after the round it follows, and no rule first named in or after it (§8, **Rounds**)."
    ) in b
    assert "no rule first named, after the round it follows" not in b
    # The case it lets through: a choice with neither still releases the hold's line.
    assert "or once the owner has chosen **Publish with what is open**, take that line out of each ticket" in b
    r = _lead("Rounds:")
    assert "on an earlier round as well" not in r
    assert (
        "before any ticket is ready: a round of the draft before it's published, or, once it's published, an "
        "edit's rounds (**An edit after publishing**). All its tickets wait (**Open findings**), whatever the "
        "owner chose (`start`, \"Spec\", step 3)."
    ) in r
    # The condition is written once, in step 3.
    assert "first named in or after" not in r
    # Pass 1: a draft's result lines, which carry the rules each round named, stay on the
    # item's issue, so a session reading the spec's issue can't tell a rule first named in the
    # choice's round. The question is never asked after such a round: the next round runs,
    # so a published spec never carries a choice after one.
    never = "never after a round that first names a rule"
    assert f"It is {never.replace('never after', 'never asked after')}: the next round runs." in r
    two = _bullet(_spec_path(), "Safety rules this touches.")
    assert f"the owner chooses after five (or `run.review_rounds`, when higher), {never}:" in two
    # The case it lets through: after five rounds that weren't clean, the question is asked.
    assert "after five rounds (or `run.review_rounds`, when that is higher) that weren't clean, the session asks the owner one question" in r
    assert "**Another round**, **Publish with what is open** or **Stop**, one question on its own, its answer posted" in two


def test_938_the_question_is_never_asked_after_a_round_that_first_names_a_rule_the_first_ask_included():
    # Pass 2, finding 2: "asked again after each further round that isn't clean, but never
    # after a round that first names a rule" limits only the repeat asks, so the first ask,
    # after a fifth round that first names a rule, still happened. The exception is a
    # sentence of its own, covering every ask.
    r = _lead("Rounds:")
    # The case it still refuses: any ask, the first included, after such a round.
    assert "It is never asked after a round that first names a rule: the next round runs." in r
    assert "but never after a round that first names a rule" not in r
    # The case it lets through: after five rounds that weren't clean, and after each further one.
    assert "after five rounds (or `run.review_rounds`, when that is higher) that weren't clean, the session asks the owner one question" in r
    assert "asked again after each further round that isn't clean." in r


def test_938_open_findings_waits_on_the_owner_s_choice_only_while_it_counts():
    # Round 3, finding 7: after the owner's **Publish with what is open**, a rule the breakdown
    # check first names keeps the hold (step 3), so §8 **Open findings** gives the open
    # findings' wait only while the choice counts, pointing to step 3 for when it does.
    o = _lead("Open findings.")
    # The case it lets through: a choice that counts, each open finding then holding.
    assert (
        "After the owner's **Publish with what is open**, while it counts (`start`, \"Spec\", step 3, "
        "**A spec under its safety rules**), they wait until each open finding is closed, as any open finding is."
    ) in o
    # The case it still refuses: a choice that doesn't count leaves the safety hold's wait.
    assert "After the owner's **Publish with what is open**, they wait until" not in o
    assert "until a round on its current body has no finding of the six kinds" in o
    assert "with no round numbered" not in o and "first named in or after" not in o


def test_938_the_changelog_has_its_note_under_unreleased():
    note = entry("#938")
    assert "Publish with what is open" in note
    assert "tests/test_safety_rule_specs.py" in note


def test_the_flow_s_decision_questions_give_a_spec_under_its_safety_rules_its_rounds():
    # Round 3, finding 7: where the flow says what rounds a document and an edit get, it
    # says the exception too, outside the hook's first flow context.
    dq = _flatten(_between(_read(FLOW), "\n## Decision questions\n", "\n## "))
    line = _bullet(dq, "Not the planning review.")
    assert "an edit after publishing one round, outside them" in line
    assert "(§8, **Rounds**; a spec under its safety rules gets rounds until one has no finding of the six kinds)" in line
