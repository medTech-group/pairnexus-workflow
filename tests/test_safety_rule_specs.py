"""#899 (ADR 0003, item 4): a spec that touches one of the project's safety
rules is read whole against it every round, until none blocks. The kit's text:
`review-panel` §8, `agents/planning-checker.md`, the guided start's Spec path
and `docs/flow.md` §2, read by heading and bold lead as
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
    f = _lead("Fixes:")
    assert "A question a round raises that touches a rule on its" in f
    assert "goes to the owner with that round, in one batch, since the next round needs the answers" in f


# --- its tickets ---------------------------------------------------------------------


def test_section_8_says_all_its_tickets_wait():
    o = _lead("Open findings.")
    assert "every build ticket of a spec under its safety rules waits" in o
    assert "until a round on its current body has no finding of the six kinds" in o
    assert "once the owner has chosen **Publish with what is open**, until each open finding is closed" in o


def test_start_holds_all_its_tickets_and_says_how_they_are_released():
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert "every build ticket of the spec is held" in b
    assert "`needs-info` in place of `ready-for-agent`" in b and "`## Planning review` section" in b
    assert '"Open:" line naming the spec\'s review' in b
    assert "until a round on its current body has no finding of the six kinds" in b
    assert "When that round is recorded" in b and "`ready-for-agent` in place of `needs-info`" in b
    assert "**Publish with what is open**" in b and "until each open finding is closed" in b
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


# --- the old-rule read -----------------------------------------------------------------


def test_section_8_describes_the_old_rule_read():
    o = _lead("The old-rule read.")
    # When it runs.
    assert "the first three specs under a safety rule on a project" in o
    assert "once after the round with no finding of the six kinds, and before the tickets are released" in o
    # Its brief: the rule before ADR 0003, in a paragraph of its own.
    assert "the whole document, every finding counted" in o
    # What it posts.
    assert 'headed "Old-rule read"' in o and "whether the new rounds had found it" in o
    # What it holds.
    assert "A finding of the six kinds among them is an open finding" in o and "holds tickets like any other" in o
    # How the three are counted.
    assert "The count is the project's spec issues that carry an \"Old-rule read\" comment" in o


def test_start_runs_the_old_rule_read_before_the_tickets_are_released():
    b = _bullet(_spec_path(), "Safety rules this touches.")
    assert '"Old-rule read"' in b and "(`review-panel` §8, **The old-rule read**)" in b


# --- the flow and the changelog ------------------------------------------------------


def test_the_flow_says_it_in_section_2():
    two = _flatten(_between(_read(FLOW), "## 2. A spec and its build tickets", "\n## "))
    assert LINE in two
    assert "rounds go on until one has no finding of the six kinds" in two
    assert "after five rounds" in two and "all its tickets wait" in two
    assert '"Old-rule read"' in two


def test_the_changelog_has_its_note_under_unreleased():
    note = entry("#899")
    assert "Safety rules this touches:" in note
    assert "Old-rule read" in note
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
    two = _flatten(_between(_read(FLOW), "## 2. A spec and its build tickets", "\n## "))
    assert "(the one read after it included:" in two


def test_a_rule_first_named_where_no_round_follows_sends_the_spec_to_one_more_round():
    # Round 1, finding 9: a rule first named by a read after the rounds, or in a round with no
    # finding of the six kinds, is read against by one more round before any ticket is ready.
    r = _lead("Rounds:")
    assert "A rule first named where no round follows that reads the whole document against it" in r
    for read in ("in a round with no finding of the six kinds", "the one read after the last round",
                 "a re-read", "the breakdown check"):
        assert read in r, read
    assert "sends the spec to one more round" in r and "before any ticket is ready" in r
    assert "an edit's rounds (**An edit after publishing**)" in r
    # The reads whose result nothing reads again say the exception.
    for lead in ("One read after the last round.", "The re-read:"):
        assert "a rule it first names excepted (**Rounds**)" in _lead(lead), lead


def test_every_read_of_the_checker_names_a_rule_and_a_naming_after_the_rounds_gets_a_round():
    # Round 1, finding 14: the checker reports a rule whatever the read, so §8 and start's
    # step 2 take a naming from each of its reads, and one after the last round gets a round.
    reads = ("the check before", "the end check", "a re-read", "the one read after the last round",
             "the breakdown check")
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


def test_the_old_rule_read_runs_once_the_spec_is_published_and_its_findings_wait_for_an_edit():
    # Round 1, finding 16: it posts on the spec's issue, so it runs after publishing, and what
    # it finds of the six kinds is never fixed in the draft: it is an open finding.
    o = _lead("The old-rule read.")
    assert "once the spec is published" in o and "before `start`'s step 3 releases its tickets" in o
    assert "never fixed in the body it read" in o
    assert "added to the spec's \"Open findings\" comment" in o and "closed by an edit (**An edit after publishing**)" in o
    two = _bullet(_spec_path(), "Safety rules this touches.")
    assert '"Old-rule read" runs once the spec is published' in two
    assert "before step 3 releases its tickets" in two
    assert "an open finding, for an edit to close, never fixed in the draft" in two
