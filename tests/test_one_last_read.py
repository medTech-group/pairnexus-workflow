"""#965: the re-reads go, but the one read after the last round (spec #956,
"The reads"; answers 9 and 15, End check fix 11), read as a text contract on
`review-panel` §8, `start`'s Spec and Map steps, the flow's "Decision
questions" and `study`'s intake, through `tests/kit_text.py`'s shared readers:
each test reads one part and checks what it requires, not its wording, so a
later rewording that keeps the rule passes (seam 1)."""

import re

from changelog_notes import entry
from kit_text import (
    FLOW,
    START,
    _between,
    _bullet,
    _flatten,
    _flow_questions,
    _flow_questions_intro,
    _map_decision,
    _planning,
    _planning_para,
    _read,
    _sentence,
    _spec_path,
)

SOURCES = (
    "skills/review-panel/SKILL.md",
    "skills/start/SKILL.md",
    "skills/next/SKILL.md",
    "skills/study/SKILL.md",
    "agents/planning-checker.md",
    "docs/flow.md",
    "docs/glossary.md",
)


def _checks() -> str:
    return _bullet(_flatten(_flow_questions()), "The checks.")


def _not_the_planning_review() -> str:
    return _bullet(_flatten(_flow_questions()), "Not the planning review.")


def _end_check() -> str:
    """`start`'s Spec step 2 end-check bullet and the bullets under it, up to
    the planning review's bullet, flattened."""
    return _between(_spec_path(), "- **The end check,**", "- Review the draft before publishing it")


# --- §8: **The re-read** is gone, and nothing names it -----------------------


def test_section_8_has_no_re_read_paragraph():
    assert "\n**The re-read" not in _planning()


def test_no_part_of_the_kit_names_the_re_read_after_each_question_round():
    for rel in SOURCES:
        text = _read(rel)
        assert "**The re-read**" not in text, rel
        assert "The re-read:" not in text, rel


def test_before_each_question_round_sends_what_the_answers_changed_to_a_later_read():
    s = _sentence(_planning_para("Before each question round:"), "never repeated")
    assert "re-read" not in s, s
    # The next planning round reads the answers' changes, or, after the last, the one read.
    assert "next planning round" in s and "one read after it" in s, s


def test_the_reads_that_can_first_name_a_safety_rule_have_no_general_re_read():
    for text in (_planning_para("Safety rules this touches."), _planning_para("Rounds:")):
        assert "a re-read" not in text
        assert "the one read after the last round" in text
        # #967 took out the breakdown check's re-read.
        assert "the breakdown check or its re-read" not in text
        assert "or the breakdown check)" in text
    spec = _spec_path()
    s = _sentence(spec, "When any read of `planning-checker`")
    assert "a re-read" not in s and "the one read after the last round" in s, s


def test_records_send_what_the_batch_changed_to_the_one_read():
    s = _sentence(_planning_para("Records:"), "the batch, sent after that round")
    assert "re-read" not in s, s
    assert "**One read after the last round**" in s and "`spec.md`" in s, s
    assert "before the body is published" in s and "saved" in s, s
    assert "**Open findings**" in s, s


def test_the_one_read_after_the_last_round_covers_only_a_spec_s_draft_or_an_edit():
    # The one read after the last round reads a spec's body only: §8 sends a
    # pull request's answers to its own one read instead (#1009, then #968).
    p = _planning_para("Before each question round:")
    s = _sentence(p, "never repeated")
    assert "one read after it (below) for a spec's draft or an edit" in s, s
    assert "or by **A pull request's one read** (below)" in s, s
    one_read = _planning_para("One read after the last round.")
    assert "pull request" not in one_read, one_read


def test_an_edit_s_batch_is_read_by_the_one_read_before_it_is_saved():
    # #966 (answer 8): an edit's questions are one batch after its round, so the
    # one read, before the body is saved, reads what their answers changed.
    s = _sentence(_planning_para("An edit after publishing"), "saved after it")
    assert "the one read (**One read after the last round**)" in s, s
    one_read = _planning_para("One read after the last round.")
    assert "what the batch's answers changed" in one_read
    assert "for an edit after publishing, before its body is saved" in one_read
    assert "re-read" not in _planning_para("An edit after publishing")


# --- §8: the one read after the last round ------------------------------------


def test_the_one_read_reads_the_fixes_the_new_d_lines_and_what_the_batch_changed():
    s = _sentence(_planning_para("One read after the last round."), "changes the body after its last round")
    for part in ("fixes", '"Decided for you" lines', "batch's answers changed"):
        assert part in s, part
    assert "re-read" not in _planning_para("One read after the last round.")


def test_the_one_read_asks_nothing_and_lists_what_it_finds_wrong_marked_open():
    p = _planning_para("One read after the last round.")
    assert "asks nothing" in _sentence(p, "reads once what changed")
    s = _sentence(p, "What it finds wrong")
    assert "fixes" in s and "marked open" in s, s


def test_the_one_read_lists_a_line_replacing_the_owner_s_words_open_never_asked():
    s = _sentence(_planning_para("One read after the last round."), "would replace the owner's own words")
    assert "marked open" in s and "never asked" in s, s
    assert "batch has passed" in s, s
    # It settles nothing, as the D-lines' rule says.
    assert "settles nothing" in s and "**Decided for you**" in s, s


def test_the_one_read_is_given_the_batch_and_the_owner_s_request():
    s = _sentence(_planning_para("One read after the last round."), "reads once what changed")
    assert "`answers.md`" in s and "the batch's post" in s and "the owner's request" in s, s


def test_a_line_replacing_the_owner_s_words_is_an_open_finding():
    s = _sentence(_planning_para("Open findings."), "is open when")
    assert "the one read found wrong" in s and "own words" in s, s
    s = _sentence(_spec_path(), "is open when the last round found it")
    assert "the one read found wrong" in s and "own words" in s, s


def test_the_flow_sends_what_the_one_read_finds_wrong_to_open_findings():
    # Round 1, findings 8 and 12: not to Further Notes, which it no longer reads.
    s = _sentence(_bullet(_flatten(_flow_questions()), "What's left"), "the one read after a spec's last round")
    assert "finds wrong is an open finding" in s and "**Open findings**" in s, s
    assert "never a Further Notes question" in s, s


def test_start_s_one_read_matches_section_8():
    p = _between(_spec_path(), "- **One read after the last round.**", "- **Open findings.**")
    assert "re-read" not in p
    for part in ('"Decided for you" lines', "batch's answers changed", "asks nothing", "marked open"):
        assert part in p, part
    s = _sentence(p, "would replace their own words")
    assert "never asked" in s and "batch has passed" in s, s


# --- start's Spec step 2: the end check keeps its ask round, no re-read ------


def test_the_spec_s_end_check_keeps_its_ask_round():
    e = _end_check()
    assert "- **Its ask findings** come back to them as one short round" in e
    assert "**Leave them open**" in e


def test_the_spec_s_end_check_has_no_re_read():
    e = _end_check()
    s = _sentence(e, "not the planning review")
    assert "no re-read" in s and "one re-read" not in s, s
    assert "**Then one re-read**" not in e
    assert "-reread-" not in e
    assert '"Re-read"' not in e
    assert "a re-read's" not in e


def test_a_session_that_carries_on_runs_no_re_read():
    s = _sentence(_end_check(), "carries on")
    assert '"End check"' in s and "never" in s and "again" in s, s
    assert "runs no re-read" in s and "only if" not in s, s


def test_the_end_check_s_round_is_read_by_the_planning_review():
    s = _sentence(_end_check(), "before it's asked")
    assert "planning review reads what it changed" in s, s


# --- start's Map step 4 and the flow: a map decision with no planning round --


def test_a_map_decision_that_changes_neither_adr_nor_glossary_keeps_the_re_read():
    m = _map_decision()
    s = _sentence(m, "changes neither an ADR nor the glossary")
    assert "keeps one re-read" in s and "last read" in s, s
    assert "-reread-" in s, s
    assert "**the owner's own words**" in s and "what the owner asked for" in s, s


def test_the_map_decision_s_re_read_asks_nothing_and_its_ask_findings_are_what_s_left():
    s = _sentence(_map_decision(), "it asks nothing")
    assert "**fix** findings" in s and "**ask** findings" in s, s
    assert "resolution comment" in s and "what's left" in s, s
    assert '"Re-read"' in s, s


def test_a_session_that_carries_on_runs_the_map_decision_s_re_read_once_when_something_changed():
    # Round 1, findings 6 and 10: the Spec path's "runs no re-read" isn't this one's.
    s = _sentence(_map_decision(), "carries on")
    # It runs with no "Re-read" post after the "End check" post, and not with one.
    assert 'only when no "Re-read" post follows the "End check" post' in s, s
    # With nothing changed, none runs.
    assert "with nothing changed, there is no re-read" in s, s


def test_the_flow_s_checks_keep_a_map_decision_s_re_read_and_no_other_end_check_re_read():
    c = _checks()
    s = _sentence(c, "no re-read follows")
    assert "end check's **ask** findings" in s and "planning review reads what it changed" in s, s
    s = _sentence(c, "changes neither an ADR nor the glossary")
    assert "keeps the re-read" in s and "last read" in s, s
    assert "**the owner's own words**" in s and "asks nothing" in s, s
    assert "resolution comment" in s and "what's left" in s, s
    # Each round after a draft no longer gets a re-read.
    assert "Each round sent after a draft exists gets one re-read" not in c
    assert "(the re-read), and stops" not in c


def test_the_flow_lists_the_reads_that_stay():
    n = _not_the_planning_review()
    s = _sentence(n, "The reads that stay")
    for read in ("the check before each round", "the end check and its **ask** round",
                 "the breakdown check", "the one read after the last round"):
        assert read in s, read
    assert "asks nothing" in s, s
    assert "re-reads once" not in n and "the re-reads and" not in n
    # Only a spec's one read posts a spec record (§8, **Records**), never a pull
    # request's (#968, round 1, findings 7 and 12).
    assert "only a spec's one read posts a spec record" in s, s


# --- the study's line (End check fix 11) -------------------------------------


def test_the_flow_s_study_line_drops_or_re_read_and_keeps_505_s_clause():
    s = _sentence(_flow_questions_intro(), "a study's intake and verdict get only")
    assert "or re-read" not in s, s
    assert re.search(r"no end check until spec #505's open question", s), s


def test_the_study_s_intake_matches_the_flow():
    intake = _flatten(_between(_read("skills/study/SKILL.md"), ". The intake\n", "\n## "))
    s = _sentence(intake, "Of the checks")
    assert "or re-read" not in s, s
    assert "no end check until spec #505's open question" in s, s


# --- the changelog ------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#965")
    for words in ("re-read", "one read after the last round", "map decision", "#505"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_one_last_read.py" in note
