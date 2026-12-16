"""#439: the flow's rules for decision questions (spec #436's "Which questions",
"What a recommendation carries", "Records" and "Not a planning review"; answers
1 to 4, 7, 17, 18 and 19 on #433), read as a text contract on `docs/flow.md` §1
and §2, as `tests/test_planning_review.py` reads the flow: each test reads one
part of the text, and checks what it requires rather than its exact wording, so
a later rewording that keeps the rule passes."""

import re

from changelog_notes import since_0110
from conftest import KIT
from workflow import context

FLOW = KIT / "docs/flow.md"


def _text() -> str:
    return FLOW.read_text(encoding="utf-8")


def _flatten(text: str) -> str:
    return " ".join(text.split())


def _flow(n: int) -> str:
    """Section n of the flow, as written."""
    text = _text()
    assert f"\n## {n}. " in text
    return text.split(f"\n## {n}. ", 1)[1].split("\n## ", 1)[0]


def _block() -> str:
    """The flow's "Decision questions" section (§1 and §2's rules), as written."""
    text = _text()
    assert "\n## Decision questions\n" in text, "the flow has a `## Decision questions` section"
    return text.split("\n## Decision questions\n", 1)[1].split("\n## ", 1)[0]


def _intro() -> str:
    """The block's opening paragraph, before its rules, flattened."""
    return _flatten(_block().split("\n- **", 1)[0])


def _rule(name: str) -> str:
    """One `- **name` rule of the block, flattened."""
    raw = _block()
    assert f"\n- **{name}" in raw, f"the block has a `- **{name}` rule"
    return _flatten(raw.split(f"\n- **{name}", 1)[1].split("\n- **", 1)[0])


def _sentence(text: str, word: str) -> str:
    """The one sentence of `text` that names `word`."""
    found = [s for s in re.split(r"(?<=[.;])\s+", text) if word in s]
    assert len(found) == 1, f"one sentence names {word!r}: {found}"
    return found[0]


def _step(n: int, section: str) -> str:
    """Step n of a flow section's numbered list, flattened."""
    raw = _flow(int(section))
    assert f"\n{n}. " in raw
    return _flatten(raw.split(f"\n{n}. ", 1)[1].split(f"\n{n + 1}. ", 1)[0].split("\n**Checklist:**", 1)[0])


def _checklist(n: int) -> str:
    return _flatten(_flow(n).split("**Checklist:**", 1)[1])


# --- which questions --------------------------------------------------------


def test_decision_questions_are_the_ones_posted_as_the_owner_s_and_named():
    s = _sentence(_intro(), "posted as the owner's")
    # The five kinds, each by where it's asked.
    assert "map decision" in s
    assert "interview" in s and "`start`'s Spec step" in s and "`next`" in s
    assert "seams" in s
    assert "**Fixes**" in s and "draft" in s and "§8" in s
    assert "after publishing" in s
    assert "**Edit the spec first**" in s and "**Add to an existing issue**" in s


def test_the_skills_that_ask_them_follow_these_rules_and_matt_pocock_s_stay_unedited():
    s = _sentence(_intro(), "the skills that ask them")
    assert "follow these rules" in s
    for skill in ("`start`", "`next`", "`review-panel` §8"):
        assert skill in s, skill
    # `conductor` asks only the charter's questions, which get the evidence rule alone.
    assert "`conductor`" not in s and "`conductor`" in _sentence(_intro(), "charter")
    # A map decision's rounds run through Matt Pocock's skills, which aren't edited.
    s = _sentence(_intro(), "`wayfinder`")
    assert "`grilling`" in s and "unedited" in s


def test_quick_tickets_get_the_end_check_and_the_decided_for_you_list_without_posted_answers():
    s = _sentence(_intro(), "quick ticket")
    assert "end check" in s
    assert "Decided for you" in s
    assert "without" in s and "posted answers" in s


def test_the_run_charter_gets_the_evidence_rule_only():
    s = _sentence(_intro(), "charter")
    assert "evidence" in s
    assert "only" in s
    assert "no checks" in s


def test_routing_choices_get_neither():
    s = _sentence(_intro(), "Routing choices")
    assert "neither" in s
    assert "**Build it now**" in s or "**Write the spec**" in s


# --- research's routing choices, each recorded in one line (#544) ------------
#
# Spec #505, answer 16: the routing choices stay out of the rules, and four of
# research's are each recorded in one line. Split out of #511 (pull request
# #541), whose reviews read the record as covering every routing choice (round
# 1) and its list as five choices (round 2), so the record is text of its own,
# after the intro's paragraph, with each choice a numbered line.


def _record() -> str:
    """The text after the block's opening paragraph and before its rules, as written."""
    head = _block().split("\n- **", 1)[0].strip()
    assert "\n\n" in head, "the record follows the block's opening paragraph"
    return head.split("\n\n", 1)[1]


def _record_choices() -> list[str]:
    return re.findall(r"^\d+\. (.+)$", _record(), re.M)


def test_four_of_research_s_routing_choices_are_each_recorded_in_one_line():
    lead = _flatten(_record().split("\n1. ", 1)[0])
    assert lead.startswith("Four routing choices"), lead
    assert "research" in lead
    for part in ("one line", "the reason", "the owner's choice"):
        assert part in lead, part


def test_the_record_lists_exactly_four_countable_choices():
    choices = _record_choices()
    # The count is read from the text: as many numbered lines as the lead says.
    assert len(choices) == 4, choices
    assert [int(n) for n in re.findall(r"^(\d+)\. ", _record(), re.M)] == [1, 2, 3, 4]
    run, professional, source, old = choices
    assert "run or skip a study" in run and "stakes record" in run
    assert "professional choice" in professional
    assert "bringing in an old note" in old
    # The source-changed choice is one choice, with its three options inside it.
    assert "source changed" in source and "one choice" in source
    options = source.split(":", 1)[1]
    for option in ("going on", "fixing the note", "re-running"):
        assert option in options, option
        # No option is a choice of its own.
        assert sum(option in c for c in choices) == 1, option


def test_each_line_goes_where_the_work_s_rounds_are_posted():
    s = _sentence(_flatten(_record()), "rounds are posted")
    for place in ("research issue", "the item's issue", "Destination item", "the spec's issue", "the decision ticket"):
        assert place in s, place
    # The research issue first; the others only when there is none.
    assert s.index("research issue") < s.index("with none") < s.index("the item's issue")


def test_routing_choices_other_than_research_s_are_not_recorded():
    # The "Routing choices" sentence stays on its own: neither the rules nor a record.
    s = _sentence(_intro(), "Routing choices")
    assert s.rstrip().endswith("get neither.")
    assert "record" not in s and "one line" not in s
    # The record names none of them, and says no other routing choice is recorded.
    record = _flatten(_record())
    assert "**Build it now**" not in record and "**Write the spec**" not in record
    assert "No other routing choice is recorded" in record


def test_old_notes_point_at_the_record():
    text = _text()
    assert "\n## Research\n" in text
    research = text.split("\n## Research\n", 1)[1].split("\n## ", 1)[0]
    assert "\n- **Old notes" in research
    rule = _flatten(research.split("\n- **Old notes", 1)[1].split("\n- **", 1)[0])
    s = _sentence(rule, "routing choice")
    assert "recorded in one line" in s and '"Decision questions"' in s


def test_a_study_s_intake_and_verdict_are_decision_questions_on_its_research_issue():
    # #511 (spec #505, answer 16): the list gains the intake and the verdict.
    s = _sentence(_intro(), "posted as the owner's")
    assert "intake" in s and "verdict" in s and "research issue" in s
    s = _sentence(_rule("Each round"), "research issue")
    assert "intake" in s and "verdict" in s


def test_a_study_s_intake_and_verdict_lose_only_checks_not_the_other_rules():
    # #511 round 1: only the end check is left out (#965 drops "or re-read": none follows a
    # spec's end check now); the evidence rule, the layout and posting word for word still
    # apply, so "only" is limited to the checks.
    s = _sentence(_intro(), "before each round")
    assert "intake" in s and "verdict" in s
    assert "of the checks" in s.casefold()
    assert "end check" in s and "#505" in s and "re-read" not in s


# --- what a recommendation carries ------------------------------------------


def test_each_recommendation_carries_its_evidence():
    s = _sentence(_rule("Evidence"), "rests on")
    assert "what it rests on" in s
    assert "what it gives up" in s
    assert "what would make it wrong" in s
    # What it rests on is something checked.
    for kind in ("file", "issue", "ADR", "answer"):
        assert kind in s, kind


def test_no_recommended_without_a_basis():
    s = _sentence(_rule("Evidence"), "(Recommended)")
    assert "no basis" in s or "nothing" in s
    assert "no \"(Recommended)\"" in s
    assert "options" in s


def test_the_evidence_follows_the_sensitive_data_rule_before_anything_is_posted():
    s = _sentence(_rule("Evidence"), "profile.md")
    assert "sensitive" in s and "findings" in s
    assert "left out and marked as left out" in s
    assert "before anything is posted" in s


def test_yes_to_all_answers_only_questions_with_a_recommendation():
    r = _rule('"Yes to all"')
    assert "only" in r and "with a recommendation" in r
    assert "again on its own" in r


def test_a_finding_about_the_owner_s_own_words_is_asked_on_its_own():
    s = _sentence(_rule('"Yes to all"'), "own words")
    assert "finding" in s and "asked on its own" in s
    # What "own words" means: typed, not accepted.
    assert "typed" in s and "accepted" in s


# --- records ------------------------------------------------------------------


def test_each_round_is_posted_as_soon_as_it_s_answered_where_the_answers_go():
    r = _rule("Each round")
    assert "as soon as it's answered" in r
    assert "not only at" in r
    # Where §1 and §2 post the owner's answers.
    assert "decision ticket" in r and "item's issue" in r and "Destination item" in r
    # The breakdown check's rounds, and an edit after publishing, go on the spec's issue.
    assert "spec's issue" in r


def test_each_round_post_carries_tags_evidence_findings_and_the_reply_word_for_word():
    r = _rule("Each round")
    assert "**accepted recommendation**" in r and "**the owner's own words**" in r
    assert "evidence" in r
    assert "findings" in r
    assert "word for word" in r


def test_confirmed_replacements_are_plain_lines():
    s = _sentence(_rule("Each round"), "confirmed")
    assert "replace" in s and "narrow" in s
    assert "plain line" in s
    assert re.search(r"answer \d+ replaces \d+: confirmed", s)


def test_flow_1_asks_its_rounds_under_decision_questions():
    assert '"Decision questions"' in _step(2, "1")
    step3 = _step(3, "1")
    assert "**Post the owner's answers**" in step3
    assert "each round as soon as it's answered" in step3
    # The existing rule stays: word for word, never a summary.
    assert "each question with the answer quoted word for word" in step3


def test_flow_2_files_an_item_s_issue_first_instead_of_the_spec_s_first_comment():
    s2 = _flatten(_flow(2))
    assert "spec's first comment" not in s2
    step1 = _step(1, "2")
    s = _sentence(step1, "files an item's issue")
    assert "before the spec is published" in s
    assert "as soon as it's answered" in step1
    assert "files an item's issue first" in _rule("Each round")


# --- the checks: fixes, what's left, and not the planning review -------------


def test_what_s_left_after_a_last_read_goes_into_further_notes_or_a_comment_on_the_spec():
    r = _rule("What's left")
    assert "last read" in r
    # A last read's ask findings are left, never asked; its fix findings are made.
    s = _sentence(r, "never asked")
    assert "**ask** findings" in s
    assert "last read's **fix** findings are made" in r
    # #967: the breakdown check's re-read, the one exception, is gone.
    assert "except the breakdown check's" not in s
    # A quick ticket's leftovers go into its "Decided for you", marked open.
    s = _sentence(r, "quick ticket")
    assert "`## Decided for you`" in s and "marked open" in s
    assert "unanswered" in r and "left open" in r
    assert "Further Notes" in r and "before" in r and "published" in r
    assert "comment on the spec's issue" in r
    assert "never only" in r


def test_each_read_s_fixes_are_listed_where_the_owner_can_object():
    r = _rule("Each read's fixes")
    assert "where the owner can object" in r
    # With a round after the read, in its post; with none, a comment straight after it; a quick ticket, above Publish it.
    assert "round" in r and "post" in r
    assert "comment on the same issue" in r
    assert "**Publish it**" in r


def test_the_checks_are_named_and_are_not_the_planning_review():
    r = _rule("Not the planning review")
    # #965: the reads that stay, each reading once, the one read after the last round the
    # only one with a spec record.
    for check in ("before each round", "end check", "breakdown check", "one read after the last round"):
        assert check in r, check
    assert "`review-panel` §8's planning review" in r
    assert "reads once" in r and "re-reads once" not in r
    assert "only a spec's one read posts a spec record" in r
    # A breakdown finding left open holds its tickets back, not the publish.
    s = _sentence(r, "stops the publish")
    assert "nothing it found" in s and "out of `ready-for-agent`" in s
    assert "#363" in s


def test_the_checks_are_named_with_the_checker_that_runs_them():
    r = _rule("The checks")
    assert "`planning-checker`" in r and "read-only" in r
    # Ask and fix, as the checker marks them.
    s = _sentence(r, "marks each finding")
    assert "what an answer means" in s and "the owner decides" in s
    assert "**fix**" in s and "the session makes it" in s
    for check in ("before the round is asked", "end check"):
        assert check in r, check
    # The end check reads all the answers before the spec or the ADR is written.
    s = _sentence(r, "(the end check)")
    assert "all the answers" in s and "before the spec" in s and "ADR" in s
    # Its round lets the owner leave a finding open, and isn't itself checked first.
    assert "**Leave them open**" in _sentence(r, "short round")
    s = _sentence(r, "before the round is asked")
    # A check's own rounds (the end check's, the breakdown check's) aren't read first, and a round's own check isn't repeated.
    assert "except a check's own rounds" in s and "end check" in s and "breakdown check" in s
    assert "never repeats a round's own check" in s
    # #965: no re-read follows the end check's round, but for a map decision with no planning
    # review, and no round after a draft exists gets one.
    s = _sentence(r, "no re-read follows")
    assert "planning review reads what it changed" in s
    s = _sentence(r, "neither an ADR nor the glossary")
    assert "only what that round changed" in s and "last read" in s
    assert "after a draft" not in r


def test_flow_2_names_the_breakdown_check_before_agree_these():
    # #967: the check reads the drafted breakdown before the owner agrees it.
    step2 = _step(2, "2")
    agree = step2.index("**Agree these**")
    check = step2.index("breakdown check")
    publish = step2.index("publish build tickets")
    assert check < agree < publish
    assert '"Decision questions"' in step2


def test_the_breakdown_check_reads_the_tickets_against_the_spec():
    r = _rule("The breakdown check")
    assert "**Agree these**" in r and "`planning-checker`" in r and "against the spec" in r
    assert "exactly one build ticket, owner task or edit" in r
    # Answer 15: criteria every ticket carries, and decisions that build nothing, are left out.
    s = _sentence(r, "exactly one build ticket")
    assert "every ticket carries" in s and "build nothing" in s and "left out" in s
    assert "`## Blocked by`" in r and "`## Bar`" in r
    assert "Only wording is a **fix**" in r
    # #967: no re-read; its ask findings of the three kinds are the batch, shown with the breakdown.
    assert "re-read" not in r
    s = _sentence(r, "Only then")
    assert "three kinds" in s and "no check before it" in s
    # A finding left open keeps its tickets from being built.
    s = _sentence(r, "left open")
    assert "out of `ready-for-agent`" in s


def test_flow_2_s_interview_and_seams_are_decision_questions():
    step1 = _step(1, "2")
    assert '"Decision questions"' in step1
    assert "seams" in _intro() and "interview" in _intro()


# --- checklists, the hook's context and the changelog -----------------------


def test_the_checklists_carry_the_checked_and_posted_rounds():
    for n in (1, 2):
        c = _checklist(n)
        assert "each round checked, posted as answered and tagged" in c, n
        # The existing lines stay.
        assert "answers posted verbatim; reviewed until clean, records posted" in c, n
    assert "tickets agreed, checked, published" in _checklist(2)


def test_a_planning_session_is_sent_to_the_rules_by_the_hook_s_first_flow_context():
    # The first flow context carries the flow's start as far as it fits: §1 and
    # §2 with their pointers, and the rules themselves or the line naming them.
    ctx = context.first_flow([FLOW])
    for heading in ("\n## 1. Planning", "\n## 2. A spec and its build tickets"):
        assert heading in ctx, heading
    assert "\n## Decision questions\n" in ctx or 'stops before "Decision questions"' in ctx


def test_the_changelog_has_a_note_and_version_is_untouched():
    # Read as the other notes are, so a release that moves them under its heading still passes.
    assert "(#439, part of spec #436)" in since_0110()
    assert "(#544, split out of #511, part of spec #505)" in since_0110()
    log = (KIT / "CHANGELOG.md").read_text(encoding="utf-8")
    start = log.index("## Unreleased\n")
    end = log.index("\n## ", start + 1)
    # No version bump: VERSION is still the last release's.
    released = log[end + 4:].split("\n", 1)[0].strip()
    assert (KIT / "VERSION").read_text().strip() == released
