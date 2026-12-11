"""#960: a round on a spec published with no spec record takes its number from the
`started` lines `review-panel` §8 **The count across sessions** keeps on GitHub, not 1.

Example: `run.review_rounds` is 3. Session A runs draft rounds 1 to 3 and posts
their `started` lines on the item's issue; its `/tmp` is lost. Session B publishes
the spec with no record. Session C edits the spec: its one round's record says
round 4, not round 1. Read as a text contract on §8 **An edit after
publishing**, by bold lead with `tests/kit_text.py`'s helpers."""

from changelog_notes import entry, since_0110
from kit_text import _flatten, _lead, _planning

EDIT = "An edit after publishing"
COUNT = "**The count across sessions**"


def _edit() -> str:
    return _flatten(_lead(_planning(), EDIT))


def test_an_edit_s_round_still_follows_the_spec_s_last_record():
    assert "the next round number after the spec's last record" in _edit()


def test_with_no_record_the_number_comes_from_the_highest_round_a_post_names():
    edit = _edit()
    # When the spec's issue has no spec record, the record can't give the number.
    assert "no spec record on the spec's issue" in edit
    # The `started` lines do, where the draft's lines went, and so does any other
    # post that shows a round ran: with lines for rounds 1 and 2 and a question
    # round raised by round 3's fix, the edit's round is 4, never 3 again.
    assert (
        "the next after the highest round a `started` line or other post "
        "on the item's issue names" in edit
    )
    assert "for a map's Destination item, the map's comments naming it" in edit
    # Counted as §8's count across sessions counts: write access, no gaps.
    assert f"counted as {COUNT} says" in edit


def test_section_8_names_the_lines_by_one_name():
    """§8 calls the line a round is counted from its `started` line, never a "round line"."""
    assert "round line" not in _flatten(_planning())


def test_the_round_on_lost_findings_is_numbered_the_same_way():
    """The other round on a spec published with no record (#914's note)."""
    assert "The one round on lost findings is numbered the same way" in _edit()


def test_changelog_note_under_unreleased():
    note = _flatten(entry("#960", since_0110()))
    assert "the highest round a `started` line or other post on the item's issue names" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_edit_round_number.py" in note
