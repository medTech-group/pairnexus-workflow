"""#967: the breakdown check runs before the owner sees the breakdown (spec
#956, "The breakdown"; answers 4, 12 and 14, Re-read fix 7, End check fixes 3
and 13, answer 25).

The session drafts the breakdown, the breakdown check reads it, and the session
makes its findings, posting its "Breakdown check" comment with the breakdown it
read, in full. Only then is the breakdown shown, with its "Decided for you"
lines and any batch of the three kinds, before **Agree these**. A change at
**Agree these** is made as the owner said, with no further read. The breakdown
check's re-read and both its **ask** rounds are gone.

Read as a text contract on the flow's §2 step 2 and **The breakdown check**,
`start`'s Spec step 3 and `next`'s line on a spec's tickets, with every other
place that named the breakdown check's re-read (§8 **Safety rules this
touches** and **Rounds**, `start`'s **Safety rules this touches**, the flow's
**What's left**, `planning-checker`), through `tests/kit_text.py`'s shared
readers: each test reads one part and checks what it requires, not its
wording, so a later rewording that keeps the rule passes (seam 1). The D-line
form is §8's **Decided for you** (#963) and the batch §8's **Fixes** (#964),
so the breakdown names them rather than restating them.
"""

import re

from changelog_notes import entry
from kit_text import (
    CHECKER,
    _bullet,
    _checker_section,
    _flatten,
    _flow_bullet,
    _flow_step,
    _planning_para,
    _read,
    _sentence,
    _spec_path,
    _spec_step_3,
)

FLAT = "(flow, \"Decision questions\", **The breakdown check**)"


def _in_order(text: str, *words: str) -> None:
    at = [text.index(w) for w in words]
    assert at == sorted(at), list(zip(words, at))


def _check() -> str:
    """Step 3 from **The breakdown check** to the end of the step, flattened."""
    step = _spec_step_3()
    assert "**The breakdown check,**" in step, "step 3 has **The breakdown check,**"
    return "**The breakdown check,**" + step.split("**The breakdown check,**", 1)[1]


def _before_check() -> str:
    """Step 3 before **The breakdown check**: the breakdown as drafted, flattened."""
    return _spec_step_3().split("**The breakdown check,**", 1)[0]


def _showing() -> str:
    """Step 3's **Show the breakdown** paragraph and its question, up to the
    step's next bold-led bullet after its options, flattened."""
    step = _spec_step_3()
    assert step.count("**Show the breakdown**") == 1, "one **Show the breakdown**"
    after = step.split("**Show the breakdown**", 1)[1]
    return after.split("- **A finding left open**", 1)[0]


def _step3_bullet(lead: str) -> str:
    return _bullet(_spec_step_3(), lead)


# --- criterion 1: the order, with no re-read and neither ask round ------------------


def test_flow_2_step_2_runs_the_check_before_the_owner_agrees():
    s = _flow_step(2, 2)
    _in_order(s, "draft the breakdown", "breakdown check", "**Agree these**", "publish build tickets")
    assert '"Decided for you"' in s and "batch" in s, s


def test_the_flow_s_breakdown_check_runs_before_the_owner_sees_the_breakdown():
    b = _flow_bullet("The breakdown check.")
    first = _sentence(b, "`planning-checker` reads")
    assert "before the owner sees" in first.lower() or "Before the owner sees" in first, first
    _in_order(b, "reads the breakdown against the spec", "makes its findings", "Only then", "**Agree these**")
    s = _sentence(b, "Only then")
    assert '"Decided for you" lines' in s and "batch" in s, s
    # No re-read, and no round after the read but the batch.
    assert "re-read" not in b, b
    assert "one more short round" not in b and "are asked too" not in b, b


def test_start_step_3_drafts_then_checks_then_posts_then_shows_then_agrees():
    step = _spec_step_3()
    _in_order(
        step,
        "Draft the breakdown",
        "**The breakdown check,**",
        '"Breakdown check"',
        "Only then show them the breakdown",
        "**Show the breakdown**",
        "**Agree these (Recommended)**",
        "**Then publish.**",
    )
    # Nothing is shown before the check: the draft is never put to them first.
    assert "Then ask:" not in _before_check()
    assert "**Agree these" not in _before_check()


def test_the_check_reads_the_breakdown_as_drafted_before_they_see_it():
    first = _sentence(_check(), "**The breakdown check,**")
    assert "before they see it" in first and FLAT in first, first
    s = _sentence(_check(), "Give `planning-checker`")
    assert "as drafted" in s and "against the spec" in s, s
    assert "as agreed" not in _check()


def test_its_post_carries_the_breakdown_it_read_in_full_once_its_findings_are_made():
    s = _sentence(_check(), 'headed "Breakdown check"')
    assert "spec's issue" in s and "nothing found" in s, s
    assert "the breakdown it read, in full" in s, s
    assert "Once you have made its findings" in s, s
    # One post: no "Breakdown re-read" ("Planning counts" still names it: #970's).
    assert '"Breakdown re-read"' not in _spec_step_3()


def test_the_breakdown_check_has_no_re_read_and_no_ask_round_of_its_own():
    c = _check()
    s = _sentence(c, "not the planning review")
    assert "one read, no re-read" in s and "one re-read" not in s, s
    assert "**Then one re-read**" not in c and "-reread-" not in c
    # Neither ask round: not "one short round" after the read, nor "one more short round".
    assert "one short round" not in c and "one more short round" not in c
    assert "**Show the redrafted breakdown**" not in c


def test_next_s_line_on_a_spec_s_tickets_checks_them_before_they_are_agreed():
    t = _flatten(_read("skills/next/SKILL.md"))
    s = _sentence(t, "breakdown check")
    assert "`start`" in s and "step 3" in s, s
    _in_order(s, "breakdown check", "**Agree these**")
    assert "before" in s.split("**Agree these**", 1)[0], s


# --- criterion 2: the D-lines ------------------------------------------------------


def test_the_breakdown_s_d_lines_take_963_s_form_and_go_in_the_post_and_tickets():
    b = _step3_bullet('Its "Decided for you" lines')
    # #963's form, named rather than restated.
    assert "`review-panel` §8, **Decided for you**" in b, b
    assert "`- **Dn.** …`" in b and '"replaces answer' in b, b
    # Numbered on from the spec's last D-number.
    assert "numbered on from the spec's last D-number" in b, b
    s = _sentence(b, '"Breakdown to publish" post')
    assert "each affected ticket's `## Decided for you`" in s, s
    assert "never in the spec's body" in s, s


def test_a_ticket_s_d_lines_name_another_issue_see_never_blocked_by():
    b = _step3_bullet('Its "Decided for you" lines')
    s = _sentence(b, '"see #n"')
    assert 'never "blocked by #n"' in s, s


def test_the_decisions_the_session_makes_from_the_check_and_at_agree_these_are_d_lines():
    a = _step3_bullet("Its ask findings")
    assert "You decide every other one" in a and '"Decided for you" line' in a, a
    b = _step3_bullet('Its "Decided for you" lines')
    assert "a change at **Agree these**" in b, b


# --- criterion 3: the batch -----------------------------------------------------------


def test_the_batch_is_the_check_s_ask_findings_of_the_three_kinds():
    a = _step3_bullet("Its ask findings")
    s = _sentence(a, "the breakdown's batch")
    assert "three kinds" in s and "the third when it can't be told" in s, s
    # The session may add to it, never take from it (End check fix 7).
    assert "never take from them" in a, a


def test_the_batch_is_shown_with_the_breakdown_with_no_check_before_it():
    p = _showing()
    s = _sentence(p, "Ask the batch first")
    assert "no check before it" in s and "**Leave them open**" in s, s
    assert '"Decision questions", above' in s, s
    # Shown with the breakdown, its D-lines and a link to the spec.
    first = _sentence(p, "with a link to the spec")
    assert '"Decided for you" lines' in first and "batch" in first, first
    # Each question shows each option's resulting `## Blocked by`.
    s = _sentence(p, "would end up with")
    assert "`## Blocked by`" in s, s
    # Posted, tagged, then the breakdown redrafted with no read after it.
    s = _sentence(p, "as soon as it's answered")
    assert "spec's issue" in s and "tagged" in s and "no read after it" in s, s


def test_the_flow_says_the_breakdown_s_batch_gets_no_check_before_it():
    s = _sentence(_flow_bullet("The breakdown check."), "Only then")
    assert "three kinds" in s and "no check before it" in s, s


# --- criterion 4: a change at Agree these ---------------------------------------------


def test_the_question_s_options_and_repeat_until_they_agree():
    labels = re.findall(r"- \*\*([^*]+)\*\*", _showing())
    assert labels == [
        "Agree these (Recommended)",
        "Change the sizes",
        "Change what blocks what",
        "Merge or split some",
    ], labels
    assert "Repeat until they agree" in _showing()


def test_a_change_at_agree_these_is_made_with_no_further_read():
    s = _sentence(_showing(), "A change here")
    assert "as they said" in s and "no further read" in s, s
    assert "exactly one ticket" in s and "what moved" in s, s


def test_a_change_breaking_their_own_words_is_asked_with_the_redraft_shown_once_more():
    s = _sentence(_showing(), "break their own words")
    assert "redrafted breakdown" in s and "shown once more" in s and "asked" in s, s


def test_the_flow_makes_a_change_at_agree_these_with_no_further_read():
    s = _sentence(_flow_bullet("The breakdown check."), "A change at **Agree these**")
    assert "no further read" in s, s


# --- criterion 5: left open, settling, carrying on --------------------------------


def test_a_batch_question_left_open_holds_its_tickets_as_today():
    b = _step3_bullet("A finding left open")
    assert "batch question" in b and "**Leave them open**" in b, b
    assert "`needs-info`" in b and "`## Breakdown check`" in b and '"Open:"' in b, b


def test_settling_is_one_round_on_its_own_terms_each_option_showing_its_blocked_by():
    p = _step3_bullet("Settling a held-back ticket.")
    assert "re-read" not in p, p
    s = _sentence(p, "one round")
    assert "no check before it" in s and "no read after it" in s, s
    s = _sentence(p, "would end up with")
    assert "`## Blocked by`" in s and "each option" in s, s


def test_a_session_carrying_on_a_breakdown_changed_at_agree_these_runs_no_read():
    p = _step3_bullet("A session that carries on")
    assert '"Breakdown re-read"' not in p and "don't carry over" not in p, p
    s = _sentence(p, "changed there")
    assert "runs no read" in s, s
    # It starts from the "Breakdown check" post's breakdown, its fixes and decisions standing.
    s = _sentence(p, 'with a "Breakdown check" post')
    assert "its listed fixes" in s and "stand" in s and "show it and ask **Agree these**" in s, s


# --- criterion 6: sensitive data -----------------------------------------------------


def test_sensitive_data_is_left_out_of_the_breakdown_s_d_lines():
    s = _sentence(_step3_bullet('Its "Decided for you" lines'), "Sensitive data")
    assert "`profile.md`" in s and "marked as left out" in s, s


def test_sensitive_data_is_left_out_of_every_open_line_under_breakdown_check():
    b = _step3_bullet("A finding left open")
    s = _sentence(b, "Sensitive data")
    assert "`profile.md`" in s and "marked as left out" in s, s
    assert 'every "Open:" line under `## Breakdown check`' in s, s


def test_a_left_re_scope_s_hold_is_an_open_line_under_breakdown_check():
    # Answer 14: an existing issue a batch answer leaves as it is, though the spec
    # changes what it builds, is held the same way, so the sensitive-data line covers it.
    b = _step3_bullet("A finding left open")
    s = _sentence(b, "leaves as it is")
    assert "held the same way" in s and '"Open:" line' in s, s


# --- every other place that named the breakdown check's re-read ---------------------


def test_no_read_names_the_breakdown_check_s_re_read():
    for text in (
        _planning_para("Safety rules this touches."),
        _planning_para("Rounds:"),
        _bullet(_spec_path(), "Safety rules this touches."),
    ):
        assert "the breakdown check or its re-read" not in text
        assert "the breakdown check" in text
    for rel in ("docs/flow.md", "skills/review-panel/SKILL.md", "skills/next/SKILL.md", CHECKER):
        t = _flatten(_read(rel))
        assert "breakdown check's re-read" not in t, rel
        assert "breakdown check, and its re-read" not in t, rel
        assert "Breakdown re-read" not in t, rel


def test_the_flow_s_what_s_left_makes_no_exception_for_the_breakdown():
    s = _sentence(_flow_bullet("What's left"), "never asked")
    assert "except the breakdown check's" not in s, s


def test_the_checker_s_ask_mark_has_no_breakdown_exception_and_its_fix_rule_stays():
    marks = _checker_section("Ask or fix")
    assert "breakdown check's re-read" not in marks
    assert "In the breakdown check, only wording is a **fix**" in marks
    reads = _checker_section("The reads")
    assert "A re-read of the breakdown check" not in reads


# --- the changelog ---------------------------------------------------------------------


def test_the_changelog_has_a_note():
    e = entry("#967")
    assert "tests/test_breakdown_first.py" in e
    assert "Words read" in e
