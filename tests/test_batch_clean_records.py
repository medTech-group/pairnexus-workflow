"""#998 (spec #956; split out of #964's pull request #997): a planning round's
record follows `review-panel` §8 **What blocks** for findings waiting for the
batch, read as text contracts (seam 1).

**What blocks** gives two sides. For an ordinary spec, a finding waiting for the
batch doesn't count, so a round whose only findings wait for it is clean. For a
spec under its safety rules, a finding whose question goes to its batch counts,
so the next round runs and reads the answers. §8 **Records** writes `--clean` or
`--not-clean` by that same rule, and no other place in §8 or `start` restates a
clean round in words that give a different result for the same round. As the
other planning text tests do, each test reads its part with `tests/kit_text.py`'s
shared readers."""

import re

from changelog_notes import entry
from kit_text import START, _flatten, _lead, _planning, _read, _sentence, _spec_path


def _para(lead: str) -> str:
    """A bold-led paragraph of `review-panel` §8, flattened."""
    return _flatten(_lead(_planning(), lead))


def _records_rule() -> str:
    """§8 **Records**' one sentence giving a round's `--not-clean`."""
    return _sentence(_para("Records:"), "`--not-clean`, for either record")


# --- seam 1: Records follows What blocks, an ordinary spec's side -------------------


def test_records_leave_a_round_clean_when_its_only_findings_wait_for_the_batch():
    # Round 1 of #997: Records wrote `--not-clean` for a round What blocks calls clean.
    s = _records_rule()
    assert "**What blocks**" in s, s
    assert re.search(r"a finding waiting for the batch leaves it `--clean`", s), s
    # The rule is What blocks' own: a round with no other finding of the six kinds is clean.
    assert "doesn't count" in _sentence(_para("What blocks."), "waiting for the batch")


# --- seam 1: Records follows What blocks, a spec under its safety rules' side ---------


def test_records_write_a_safety_spec_s_round_not_clean_when_a_finding_goes_to_its_batch():
    # Round 2 of #997: the fix for round 1 wrote `--clean` for this round, ending a
    # safety-rule spec's rounds with no round reading the batch's answers.
    s = _records_rule()
    m = re.search(r"for a spec under its safety rules a finding whose question goes to its batch "
                  r"makes it `--not-clean`, so the next round runs and reads the answers", s)
    assert m, s
    # What blocks says the same for the same round.
    w = _sentence(_para("What blocks."), "the next round runs and reads the answers")
    assert "spec under its safety rules" in w and "goes to its batch counts" in w, w


def test_records_count_only_the_findings_what_blocks_counts():
    s = _records_rule()
    # Notes alone never make a round's record not clean.
    assert "notes alone leave it `--clean`" in s, s
    # No bare restatement of "a finding of the six kinds" that drops either side.
    assert "only when the round has a finding of the six kinds" not in s, s


# --- seam 1: the part working, no other clean result in §8 or start --------------------

# Sentences restating a clean round as "no finding of the six kinds" give What
# blocks' result only for a spec under its safety rules, where every finding sent
# to its batch counts. These are about such a spec without naming it in the
# sentence itself: **Stop** is only asked of one (§8 **Rounds**), "Such a spec"
# follows a sentence naming it, and the old-rule read runs only for one.
_SAFETY_ONLY = (
    "**Stop** ends the rounds there",
    "Once the owner has chosen **Stop** after an edit",
    "Such a spec's rounds read the whole document against the named rules",
    "It runs once the spec is published, after a round on its current body",
)


def _restating(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.;])\s+(?=[A-Z*\"(`])", _flatten(text))
    return [s for s in sentences if re.search(r"no finding of (the|its) six kinds", s)]


def test_no_place_in_section_8_or_start_gives_a_different_clean_result_for_the_same_round():
    for where, text in (("§8", _planning()), ("start", _read(START))):
        for s in _restating(text):
            if "waiting for the batch" in s:  # What blocks' own rule
                assert "doesn't count" in s, (where, s)
                continue
            assert ("under its safety rules" in s
                    or any(s.startswith(lead) for lead in _SAFETY_ONLY)), (where, s)


def test_the_safety_only_sentences_are_about_a_spec_under_its_safety_rules():
    # Guards _SAFETY_ONLY: each sits where only a spec under its safety rules goes.
    rounds = _para("Rounds:")
    assert rounds.index("**A spec under its safety rules**") < rounds.index("**Stop** ends the rounds there")
    old = _para("The old-rule read.")
    assert "first three specs under a safety rule" in old, old
    named = _flatten(_lead(_read(START), "Safety rules this touches."))
    assert "Such a spec's rounds read the whole document" in named, named
    held = _flatten(_lead(_read(START), "A spec under its safety rules"))
    assert "Once the owner has chosen **Stop** after an edit" in held, held
    for where, text in (("§8", _planning()), ("start", _read(START))):
        for lead in _SAFETY_ONLY:
            found = [s for s in _restating(text) if s.startswith(lead)]
            assert len(found) <= 1, (where, lead)


def test_a_rule_first_named_in_a_clean_round_takes_the_clean_round_from_what_blocks():
    # A round whose only findings wait for the batch is clean, so no round follows it:
    # a rule it first names still sends the spec to one more round.
    for where, s in (
        ("§8 Rounds", _sentence(_para("Rounds:"), "A rule first named where no round follows")),
        ("start", _sentence(_flatten(_read(START)), "A rule first named where no round follows")),
    ):
        assert "**What blocks**" in s and "clean round" in s, (where, s)
        assert "no finding of" not in s, (where, s)


def test_start_s_map_decision_takes_a_clean_round_from_what_blocks():
    s = _sentence(_flatten(_read(START)), "Then the ADR and glossary written on a branch")
    assert "until a round is clean" in s and "**What blocks**" in s, s
    assert "no finding of" not in s, s


def test_start_s_spec_review_still_takes_a_clean_round_from_what_blocks():
    s = _sentence(_spec_path(), "until a round is clean")
    assert "**What blocks**" in s and "no finding of" not in s, s


# --- seam 2: the changelog note ------------------------------------------------------------


def test_changelog_note_under_unreleased():
    note = entry("#998")
    assert "**Records**" in note and "`--clean`" in note and "`--not-clean`" in note
    assert "safety rules" in note
    assert "tests/test_batch_clean_records.py" in note
    # Seam 2: the note states the change in words on each words-read path.
    assert "Words read" in note
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
