"""#971 (spec #956, "Where the rules go"; answers 15 and 16): `planning-checker`'s
reads, its inputs, its marks of the three kinds and what settles an answer,
read as text contracts through `tests/kit_text.py`'s shared readers, so a
later rewording that keeps the rule passes (seam 1)."""

from kit_text import (
    CHECKER,
    PANEL,
    START,
    _bullet,
    _checker_section,
    _flatten,
    _in_order,
    _lead,
    _map_decision,
    _planning_para,
    _quick_ticket_step_1,
    _read,
    _sentence,
)


def _reads() -> str:
    return _checker_section("The reads")


def _inputs() -> str:
    return _checker_section("Your inputs")


def _marks() -> str:
    return _checker_section("Ask or fix")


# --- its reads (criterion 1) ---------------------------------------------------


def test_there_is_no_other_re_read():
    # Its four reads are test_planning_checker.py's `test_it_names_the_four_reads`.
    assert "There is no other re-read" in _reads()


def test_the_last_read_is_a_spec_s_an_edit_s_a_pull_request_s_a_quick_ticket_s_and_the_kept_map_re_read():
    s = _sentence(_bullet(_reads(), "The last read:"), "the one read after")
    for read in ("a spec's or an edit's last round", "a pull request's one read", "a quick ticket's one re-read"):
        assert read in s, read
    # Answer 15: the end check's re-read stays only for a map decision with no planning round.
    assert "map decision changing neither an ADR nor the glossary" in s, s
    assert "end check's re-read" in s, s


def test_the_last_read_says_what_changed_after_a_round_or_an_end_check_and_asks_nothing():
    # That it reads only what changed is test_planning_checker.py's `test_it_names_the_four_reads`.
    last = _bullet(_reads(), "The last read:")
    after_round = _sentence(last, "after a planning round")
    for part in ("fixes", 'the new "Decided for you" lines', "what the batch's answers changed"):
        assert part in after_round, part
    # #969's pass 1 note: the decisions the session took of the end check's other ask findings.
    assert "the decisions the session took of its other **ask** findings" in after_round, after_round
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


def test_each_last_read_s_directory_is_the_one_the_skills_fill():
    inputs = _inputs()
    assert "`/tmp/plan-check-<issue>-after/`" in inputs and "`/tmp/plan-check-<issue>-pr-after/`" in inputs
    # The skills fill the same directories (#968's note: the agent named no read for them).
    assert "/tmp/plan-check-<issue>-after/" in _planning_para("One read after the last round.")
    assert "/tmp/plan-check-<issue>-pr-after/" in _planning_para("A pull request's one read.")
    assert "/tmp/plan-check-<issue>-reread-<n>/" in _quick_ticket_step_1()
    assert "/tmp/plan-check-<issue>-reread-<n>/" in _map_decision()


# --- its inputs (criterion 2) ----------------------------------------------------


def test_a_last_read_is_told_what_changed_since_the_read_it_follows_and_the_fixes_after_it():
    # Round 1, findings 6 and 9: a quick ticket's or a map decision's last read
    # (`reread`) has no `since.md`, so the session tells it what changed.
    s = _sentence(_inputs(), "for a last read, which read or round it follows")
    assert "what changed since it" in s, s
    assert "the fixes the session made after that read" in s, s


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


def _three_kinds_sentence(words: str) -> str:
    """The one sentence of **Ask or fix** with `words`, asserting it is in
    **The three kinds.**, the section's last paragraph."""
    marks = _marks()
    s = _sentence(marks, words)
    _in_order(marks, "**The three kinds.**", s)
    return s


def test_it_marks_the_three_kinds_at_the_reads_that_mark_them():
    where = _three_kinds_sentence("At the reads that mark them")
    for read in ("the check before a round once a draft exists", "a quick ticket's end check", "the breakdown check"):
        assert read in where, read
    assert "each **ask** finding" in where and "the session's to decide" in where, where
    # The kinds are the list closing the same sentence.
    assert "would change the owner's own words" in where and "never only an accepted recommendation" in where
    assert "touches one of the project's safety rules" in where
    assert "no basis for a recommendation" in where
    assert "the third" in _three_kinds_sentence("When you can't tell whether it is one of them")


def test_the_second_kind_points_to_the_safety_rules_where_they_are():
    # Round 1, findings 7 and 10: the safety rules' section comes before **Ask or fix**.
    s = _three_kinds_sentence("touches one of the project's safety rules")
    assert "the project's safety rules (above)" in s and "(below)" not in s, s
    _in_order(_read(CHECKER), "\n## The project's safety rules\n", "\n## Ask or fix\n")


def test_its_report_carries_each_ask_finding_s_kind():
    report = _checker_section("How to report")
    s = _sentence(report, "**Mark:**")
    assert "the three kinds" in s and "the session's to decide" in s, s


def test_the_ask_mark_sends_only_the_three_kinds_once_a_draft_exists():
    ask = _bullet(_marks(), "ask**:")
    assert "only the three kinds" in ask and "decides the rest" in ask, ask


def test_the_reads_that_mark_the_kinds_agree_with_section_8_s_reviewers():
    # Both of §8's reviewers mark the same three kinds, the third when they can't tell.
    both = _planning_para("Both briefs")
    assert "the third kind when you can't tell" in both, both


# --- what settles an answer (criterion 4) ------------------------------------------


def _conflicts_sentence(words: str) -> str:
    """The one sentence of "What to look for" with `words`, asserting it is in
    the first kind, **Conflicts between answers:**."""
    kinds = _checker_section("What to look for")
    s = _sentence(kinds, words)
    _in_order(kinds, "**Conflicts between answers:**", s, "2. **Combinations that break:**")
    return s


def test_a_decided_for_you_line_naming_the_accepted_recommendation_it_replaces_settles_it():
    s = _conflicts_sentence('"Decided for you" line')
    assert "naming the accepted recommendation it replaces" in s, s
    assert "unless the owner objected after it" in s, s


def test_a_line_replacing_the_owner_s_own_words_is_reported_as_an_ask():
    s = _conflicts_sentence("settles nothing")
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

    words = _lead(entry("#971"), "Words read:")
    for before, after in (("+1,738", "+2,065"), ("+3,175", "+3,502"), ("+1,774", "+1,774"), ("+337", "+337")):
        assert before in words and after in words
    assert "#1027" in words and "item 5" in words
    assert "needs-human" not in words


def test_the_changelog_says_which_repeats_it_leaves_to_the_wording_pass():
    # Round 1, finding 11: the repeats are sentences found twice or more,
    # within one file or across the files, not only across two of them.
    from changelog_notes import entry

    s = _sentence(_lead(entry("#971"), "Words read:"), "the exact repeats found")
    assert "twice or more" in s and "within a file or across them" in s, s
    for name in ("`docs/flow.md`", "`start`", "`review-panel`", "`planning-checker`", "`correctness-reviewer`"):
        assert name in s, name
    assert "in two of the files" not in s, s
