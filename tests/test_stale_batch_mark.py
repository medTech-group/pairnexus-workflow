"""#1005 (spec #956, "The batch"; split out of #1000's pull request #1003):
`planning-checker` gives one mark for a batch question the current draft no
longer fits that is about an answer tagged **the owner's own words**, read as
text contracts (seam 1).

The case (round 1 of #1003, finding 11; round 2, finding 7): round 1's finding
would change answer 7, tagged the owner's own words, and waits for the batch;
round 2's fix rewrites the lines it quotes. Before the batch, the checker's read
calls its question a wrong fact, to drop or reword, but **Ask or fix** said a
finding about the owner's own words is "always **ask**", so the stale question
went back to the session as an **ask** and was put to the owner as it stood.
Dropping or rewording it changes no answer, so both places now give it
**fix**, the exception stated in **Ask or fix** itself, as it names the
breakdown check's re-read as its exception. A finding about their words that
the current draft still contains keeps **ask**. Each test reads its part with
`tests/kit_text.py`'s shared readers."""

from changelog_notes import entry
from kit_text import _bullet, _checker_section, _sentence, _sentences

STALE = "no longer contains"


def _before_a_round() -> str:
    """`planning-checker`'s **Before a round:** read, flattened."""
    return _bullet(_checker_section("The reads"), "Before a round:")


def _ask_or_fix() -> str:
    """`planning-checker`'s "Ask or fix", flattened."""
    return _checker_section("Ask or fix")


def _mark(sentence: str) -> str | None:
    """The one mark a sentence gives, or None when it gives none or both."""
    marks = {m for m in ("ask", "fix") if f"**{m}**" in sentence}
    return marks.pop() if len(marks) == 1 else None


def _read_s_mark() -> str | None:
    """The mark the read gives a batch question the current draft no longer fits."""
    return _mark(_sentence(_before_a_round(), STALE))


def _rule_s_mark() -> str | None:
    """The mark **Ask or fix** gives the same question: its exception's, when
    the owner's-own-words rule names one, else the rule's own."""
    own = [s for s in _sentences(_ask_or_fix()) if STALE in s and "batch question" in s]
    if own:
        assert len(own) == 1, own
        return _mark(own[0])
    return _mark(_sentence(_ask_or_fix(), "tagged as the owner's own words"))


# --- one mark, in both places -------------------------------------------------------------------


def test_the_read_and_ask_or_fix_give_a_stale_batch_question_one_mark():
    # Fails while the two disagree: the read's mark against **Ask or fix**'s.
    assert _read_s_mark() == _rule_s_mark(), (_read_s_mark(), _rule_s_mark())


def test_the_mark_is_fix_since_dropping_or_rewording_it_changes_no_answer():
    assert _read_s_mark() == "fix"
    assert _rule_s_mark() == "fix"
    s = _sentence(_ask_or_fix(), STALE)
    assert "changes no answer" in s, s


def test_the_read_s_fix_covers_a_question_about_the_owner_s_own_words():
    s = _sentence(_before_a_round(), STALE)
    assert "the owner's own words" in s, s


def test_ask_or_fix_states_the_exception_where_the_rule_is():
    # As it names the breakdown check's re-read as its exception.
    # The rule says it has one, and the exception follows it.
    rule = _sentence(_ask_or_fix(), "tagged as the owner's own words")
    assert "save one" in rule, rule
    exception = _sentence(_ask_or_fix(), STALE)
    assert "exception" in exception and "batch question" in exception, exception
    assert "**Before a round**" in exception, exception


# --- a finding the current draft still contains keeps ask ---------------------------------------


def test_a_finding_about_their_words_the_current_draft_still_contains_keeps_ask():
    # Only the owner changes their words.
    rule = _sentence(_ask_or_fix(), "tagged as the owner's own words")
    assert "**ask**" in rule and "only the owner changes their words" in rule, rule
    kept = [s for s in _sentences(_ask_or_fix()) if "still contains" in s and "can't tell" not in s]
    assert len(kept) == 1 and _mark(kept[0]) == "ask", kept


def test_a_question_the_checker_can_t_tell_is_stale_is_not_dropped():
    # When it can't tell, nothing is dropped (`review-panel` §8, **Fixes**: "only as its check says").
    s = _sentence(_ask_or_fix(), "whether the current draft still contains")
    assert "can't tell" in s and "**ask**" in s, s


# --- the changelog --------------------------------------------------------------------------------


def test_changelog_note_under_unreleased():
    note = entry("#1005")
    assert "own words" in note
    assert "tests/test_stale_batch_mark.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
