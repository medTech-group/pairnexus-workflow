"""#934 (ADR 0003, item 4): a project's first three specs under a safety rule
get one more round read as the rule before ADR 0003 read, the "Old-rule read".
It runs once, after publishing, before the spec's safety hold is released, on
every path that releases it. The kit's text: `review-panel` §8, the guided
start's Spec path and its carrying-on row, `docs/flow.md` and the changelog,
read by heading and bold lead as `tests/test_safety_rule_specs.py` reads them."""

import re

from changelog_notes import entry
from kit_text import _between, _bullet, _flatten, _held_back_row, _lead as _lead_in, _planning, _read, _spec_path

FLOW = "docs/flow.md"
NAME = '"Old-rule read"'
POINTER = "(`review-panel` §8, **The old-rule read**)"


def _read_para() -> str:
    """§8's **The old-rule read** paragraph, flattened."""
    return _flatten(_lead_in(_planning(), "The old-rule read."))


def _carry_on_row() -> str:
    return _flatten(_held_back_row())


def _release_paths() -> dict[str, str]:
    """Every place in `start` that releases a spec's safety hold."""
    return {
        "step 3 at publishing": _bullet(_spec_path(), "A spec under its safety rules"),
        "the carrying-on row": _carry_on_row(),
        "Closing an open finding": _bullet(_spec_path(), "Closing an open finding"),
    }


def _sentences_naming_it(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.;])\s+", text) if NAME in s or "old-rule read" in s.lower()]


# --- §8 describes it ---------------------------------------------------------------


def test_section_8_describes_the_old_rule_read():
    o = _read_para()
    # Which specs, and its brief: the rule before ADR 0003, in a paragraph of its own.
    assert "first three specs under a safety rule" in o
    assert "read as the rule before ADR 0003 read" in o
    assert "the whole document, every finding counted" in o
    assert "isn't one of the spec's rounds and gets no spec record" in o
    # What it posts.
    assert f"in one comment headed {NAME}" in o and "whether the new rounds had found it" in o
    # What it holds.
    assert "A finding of the six kinds among them is an open finding" in o
    assert "holds tickets like any other" in o
    # How the three are counted.
    assert f"The count is the project's spec issues that carry an {NAME} comment" in o
    assert "with three, there is no fourth" in o


def test_no_count_takes_it_as_a_round():
    """Round 1, finding 9: its comment on the spec's issue, where a spec
    session's pull request counts its rounds, is never read as a round no line
    names, so it can't make a later session post "count not found"."""
    o = _read_para()
    assert "It posts no `started` or result line, and no count (**The count across sessions**) takes it as a round" in o


def test_one_place_says_when_it_runs():
    o = _read_para()
    assert "once the spec is published" in o
    assert "after a round on its current body has no finding of the six kinds" in o
    assert "before its safety hold is released" in o
    # Every other place points there, and none says the timing again.
    for where, text in _release_paths().items():
        assert POINTER in text, where
        for s in _sentences_naming_it(text):
            assert "once the spec is published" not in s, where
            assert "after the round with no finding" not in s, where


def test_one_name_for_the_body_it_read():
    o = _read_para()
    assert "the body it read" in o
    assert "draft" not in o
    for where, text in _release_paths().items():
        for s in _sentences_naming_it(text):
            assert "draft" not in s, where


# --- a spec that owes it gets it on every path that releases the hold ---------------


def test_section_8_says_when_a_spec_owes_it():
    o = _read_para()
    assert f"fewer than three spec issues with an {NAME} comment and it has none" in o
    assert "Whatever releases the hold runs it first while the spec still owes it" in o
    # It names the three paths, so none is missed.
    for path in ("step 3 at publishing", "the carrying-on row", "**Closing an open finding**"):
        assert path in o, path


def test_planning_review_round_1_finding_13():
    """Round 1, finding 13: planning review."""
    o = _read_para()
    assert (
        f"fewer than three spec issues with an {NAME} comment and it has none, "
        "counting only those from an account with write access"
    ) in o


def test_every_path_that_releases_the_hold_runs_it_first():
    for where, text in _release_paths().items():
        names = _sentences_naming_it(text)
        assert names, f"{where} names the {NAME}"
        assert any("owes" in s for s in names), where


def test_step_3_runs_it_before_the_tickets_are_published():
    """#976: before **Then publish** posts its "Breakdown to publish", not only
    before it writes the tickets, since a session that carries on publishes
    from that post with no further read.

    Round 1, finding 6: its comment is posted before that post too, so a
    session that stops after the post doesn't still owe the read; the post's
    holds stand in for the published tickets' (§8's "posted last")."""
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert f"its {NAME} first" in b
    assert (
        'before **Then publish** posts "Breakdown to publish" as well, its comment included: '
        "that post's holds stand in for the published tickets' (`review-panel` §8, **The old-rule read**)"
    ) in b
    assert "writes the tickets" not in b


def test_a_stop_after_the_post_publishes_the_tickets_its_read_holds_held():
    """#976's case: a read whose finding of the six kinds names ticket T, then
    a stop after the "Breakdown to publish" post. The read ran before the post,
    so the post gives T held (`needs-info`, its `## Planning review` "Open:"
    line), and the session that carries on publishes it as posted, held."""
    spec = _spec_path()
    safety = _bullet(spec, "A spec under its safety rules")
    # The read's finding holds T as any open finding does: needs-info and an "Open:" line.
    assert f"a finding of the six kinds from its {NAME}, holds tickets as any open finding does" in safety
    left_open = _bullet(spec, "A finding the planning review left open")
    assert "`needs-info` in place of `ready-for-agent`" in left_open
    assert "a `## Planning review` section" in left_open and '"Open:"' in left_open
    # The read runs before the post, and the post gives T with that section.
    publish = _bullet(spec, "Then publish")
    assert 'headed "Breakdown to publish"' in publish
    assert "It also gives each ticket held back with its `## Planning review` section" in publish
    assert spec.index(f"running its {NAME} first") < spec.index('headed "Breakdown to publish"')
    # The session that carries on publishes it as posted, held, with no further read.
    carry = _bullet(spec, "A session that carries on")
    assert "publish from it exactly as posted, in the order above, with no further read" in carry
    assert "each `ready-for-agent` but the ones held back, which get `needs-info` and their section" in publish


def test_closing_keeps_the_one_release_and_runs_the_read_first():
    c = _bullet(_spec_path(), "Closing an open finding")
    # #899's release, word for word, then the read first.
    assert (
        "It is released only as **A spec under its safety rules** says, by the next round on the spec's "
        "current body that has no finding of the six kinds, after **Publish with what is open** as well"
    ) in c
    assert f"its {NAME} first where it owes one {POINTER}" in c


def test_the_carrying_on_row_runs_it_before_it_takes_the_line_out():
    row = _carry_on_row()
    assert "**A spec under its safety rules**" in row
    assert f"its {NAME} first where it owes one {POINTER}" in row


# --- its findings -------------------------------------------------------------------


def test_its_findings_of_the_six_kinds_are_open_findings_closed_by_an_edit():
    o = _read_para()
    assert "never fixed in the body it read" in o
    assert "it is added to the spec's \"Open findings\" comment" in o
    assert "is closed by an edit (**An edit after publishing**)" in o
    # Start says the same where it holds tickets.
    b = _bullet(_spec_path(), "A spec under its safety rules")
    assert f"a finding of the six kinds from its {NAME}" in b and "holds tickets as any open finding does" in b


def test_its_comment_is_posted_last_after_its_findings_hold_tickets():
    """Round 1, findings 8 and 12: the comment is what ends the debt, so a
    session that stops between posting it and holding tickets would let the
    next release the hold with the findings in no "Open findings" comment."""
    o = _read_para()
    added = 'it is added to the spec\'s "Open findings" comment (posting the comment if there is none)'
    last = (
        f'The {NAME} comment is posted last, once each such finding is in "Open findings" and the published '
        "tickets it holds are held, so a session that stops before then still owes the read"
    )
    assert added in o and last in o
    assert o.index(added) < o.index(last)


# --- the flow and the changelog ------------------------------------------------------


def test_the_flow_names_it_in_a_few_words_outside_sections_1_and_2():
    flow = _read(FLOW)
    head = flow.split("\n## Decision questions\n", 1)[0]
    assert "Old-rule read" not in head
    dq = _flatten(_between(flow, "\n## Decision questions\n", "\n## "))
    (s,) = [s for s in re.split(r"(?<=\.)\s+", dq) if NAME in s]
    assert "(§8, **The old-rule read**)" in s
    assert len(s.split()) <= 25, s


def test_the_changelog_has_its_note_under_unreleased():
    note = entry("#934")
    assert "Old-rule read" in note
    assert "tests/test_old_rule_read.py" in note


def test_the_changelog_has_976s_note_under_unreleased():
    note = entry("#976")
    assert "Old-rule read" in note and "Breakdown to publish" in note
    assert "tests/test_old_rule_read.py" in note
