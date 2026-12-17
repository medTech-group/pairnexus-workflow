"""#971 (spec #956, "Where the rules go"; answers 15 and 16): `planning-checker`'s
reads, its inputs, its marks of the three kinds and what settles an answer,
read as text contracts through `tests/kit_text.py`'s shared readers, so a
later rewording that keeps the rule passes (seam 1)."""

import re

from kit_text import (
    CHECKER,
    PANEL,
    START,
    _between,
    _bullet,
    _checker_section,
    _flatten,
    _map_decision,
    _planning_para,
    _quick_ticket_step_1,
    _read,
    _sentence,
)


def _reads() -> str:
    return _checker_section("The reads")


def _last_read() -> str:
    return _bullet(_reads(), "The last read:")


def _inputs() -> str:
    return _checker_section("Your inputs")


def _marks() -> str:
    return _checker_section("Ask or fix")


def _description() -> str:
    head = _read(CHECKER).split("---\n", 2)[1]
    (line,) = [l for l in head.splitlines() if l.startswith("description: ")]
    return line


# --- its reads (criterion 1) ---------------------------------------------------


def test_its_reads_are_the_check_before_a_round_the_end_check_the_breakdown_check_and_the_last_read():
    raw = _between(_read(CHECKER), "\n## The reads\n", "\n## ")
    leads = re.findall(r"^- \*\*([^*]+)\*\*", raw, re.M)
    assert leads == ["Before a round:", "The end check:", "The breakdown check:", "The last read:"], leads
    assert "There is no other re-read" in _reads()


def test_the_last_read_is_a_spec_s_an_edit_s_a_pull_request_s_a_quick_ticket_s_and_the_kept_map_re_read():
    s = _sentence(_last_read(), "the one read after")
    for read in ("a spec's or an edit's last round", "a pull request's one read", "a quick ticket's one re-read"):
        assert read in s, read
    # Answer 15: the end check's re-read stays only for a map decision with no planning round.
    assert "map decision changing neither an ADR nor the glossary" in s, s
    assert "end check's re-read" in s, s


def test_the_last_read_reads_only_what_changed_and_asks_nothing():
    last = _last_read()
    assert "only what changed since the read or round it follows, against all the rest" in last
    after_round = _sentence(last, "after a planning round")
    for part in ("fixes", 'the new "Decided for you" lines', "what the batch's answers changed"):
        assert part in after_round, part
    # #969's pass 1 note: the decisions the session took of the end check's other ask findings.
    assert "the decisions the session took of its other **ask** findings" in after_round, after_round
    assert "Report only findings that involve what changed" in last
    assert "It asks nothing" in last


def test_no_re_read_after_the_draft_or_an_edit_s_questions_is_left():
    text = _flatten(_read(CHECKER))
    for gone in (
        "- **A re-read:**",
        "A re-read after the draft",
        "a round of questions sent after the draft",
        "edit after publishing that sent its questions",
        "a last re-read",
    ):
        assert gone not in text, gone
    desc = _description()
    assert "the re-reads" not in desc and "last read" in desc, desc


def test_each_last_read_s_directory_is_the_one_the_skills_fill():
    inputs = _inputs()
    assert "`round`, `end`, `breakdown` or `reread`" in inputs, inputs
    assert "`/tmp/plan-check-<issue>-after/`" in inputs and "`/tmp/plan-check-<issue>-pr-after/`" in inputs
    # The skills fill the same directories (#968's note: the agent named no read for them).
    assert "/tmp/plan-check-<issue>-after/" in _planning_para("One read after the last round.")
    assert "/tmp/plan-check-<issue>-pr-after/" in _planning_para("A pull request's one read.")
    assert "/tmp/plan-check-<issue>-reread-<n>/" in _quick_ticket_step_1()
    assert "/tmp/plan-check-<issue>-reread-<n>/" in _map_decision()


# --- its inputs (criterion 2) ----------------------------------------------------


def test_its_inputs_take_the_decided_for_you_lines_kept_elsewhere():
    s = _sentence(_inputs(), '"Decided for you" lines kept outside')
    for where in ("a planning pull request's body", '"Breakdown to publish" post', "an earlier edit's"):
        assert where in s, where


def test_every_read_that_marks_the_kinds_and_every_last_read_gets_the_owner_s_request_tagged():
    s = _sentence(_inputs(), "raised the work")
    for read in ("Before a round", "every read that marks the kinds", "every last read"):
        assert read in s, read
    assert "word for word, tagged **the owner's own words**" in s, s
    # A quick ticket's request is its item's issue, tagged the same at its end check and last read.
    q = _sentence(_inputs(), "For a quick ticket's end check, and its last read")
    assert "the item's issue, tagged **the owner's own words**" in q, q


def test_one_tag_name_the_owner_s_own_words_on_a_quick_ticket_too():
    text = _flatten(_read(CHECKER))
    assert "person's own words" not in text
    q = _sentence(_inputs(), "For a quick ticket's end check, and its last read")
    assert "tagged **accepted recommendation** or **the owner's own words**" in q, q
    m = _sentence(_marks(), "On a quick ticket, which posts no answers")
    assert "the item's issue counts as **the owner's own words**" in m, m


# --- its marks of the three kinds (criterion 3) -----------------------------------


def _three_kinds() -> str:
    marks = _marks()
    assert "**The three kinds.**" in marks
    return marks.split("**The three kinds.**", 1)[1]


def test_it_marks_the_three_kinds_at_the_reads_that_mark_them():
    k = _three_kinds()
    where = _sentence(k, "At the reads that mark them")
    for read in ("the check before a round once a draft exists", "a quick ticket's end check", "the breakdown check"):
        assert read in where, read
    assert "each **ask** finding" in where and "the session's to decide" in where, where
    assert "would change the owner's own words" in k and "never only an accepted recommendation" in k
    assert "touches one of the project's safety rules" in k
    assert "no basis for a recommendation" in k
    assert "When you can't tell" in k and "the third" in _sentence(k, "When you can't tell")


def test_its_report_carries_each_ask_finding_s_kind():
    report = _checker_section("How to report")
    s = _sentence(report, "**Mark:**")
    assert "the three kinds" in s and "the session's to decide" in s, s


def test_the_ask_mark_sends_only_the_three_kinds_once_a_draft_exists():
    ask = _bullet(_marks(), "ask**:")
    assert "only the three kinds" in ask and "decides the rest" in ask, ask
    assert "a last read" in ask and "left open" in ask, ask


def test_the_reads_that_mark_the_kinds_agree_with_section_8_s_reviewers():
    # Both of §8's reviewers mark the same three kinds, the third when they can't tell.
    both = _planning_para("Both briefs")
    assert "the third kind when you can't tell" in both, both


# --- what settles an answer (criterion 4) ------------------------------------------


def _conflicts() -> str:
    kinds = _checker_section("What to look for")
    return kinds.split("**Conflicts between answers:**", 1)[1].split(" 2. ", 1)[0]


def test_a_decided_for_you_line_naming_the_accepted_recommendation_it_replaces_settles_it():
    s = _sentence(_conflicts(), '"Decided for you" line')
    assert "naming the accepted recommendation it replaces" in s, s
    assert "unless the owner objected after it" in s, s


def test_a_line_replacing_the_owner_s_own_words_is_reported_as_an_ask():
    s = _sentence(_conflicts(), "settles nothing")
    assert "replace an answer tagged **the owner's own words**" in s, s
    assert "**ask**" in s, s


def test_the_skills_point_to_the_reads_the_checker_names():
    # Each kept read in the skills is one of the checker's: §8's one reads and start's re-reads.
    assert "`planning-checker` reads once" in _planning_para("One read after the last round.")
    assert "`planning-checker` reads once" in _planning_para("A pull request's one read.")
    assert "One re-read in all," in _read(START)
    assert "One read after the last round." in _read(PANEL)


# --- the changelog ----------------------------------------------------------------


def test_the_changelog_has_a_note_with_the_words_read():
    from changelog_notes import entry, released
    from conftest import KIT

    e = entry("#971")
    assert "`planning-checker`" in e and "tests/test_checker_reads.py" in e
    assert "Words read:" in e and "answer 16" in e
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelog_states_item_5_s_sum_on_each_path_and_the_wording_pass():
    # Criterion 6, at the owner's choice ("Merge and file a pass"): the sum of
    # item 5's stated changes on each path, before this ticket and with it, the
    # ceilings raised by it with the reason, and the pass filed as #1027.
    from changelog_notes import entry

    words = entry("#971").split("- **Words read:**", 1)[1].split("\n- ", 1)[0]
    for before, after in (("+1,738", "+2,052"), ("+3,175", "+3,489"), ("+1,774", "+1,774"), ("+337", "+337")):
        assert before in words and after in words
    assert "#1027" in words and "item 5" in words
    assert "needs-human" not in words
