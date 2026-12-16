"""#1012: closing an open finding asks the owner's question in the edit's batch
(spec #956, "The batch", "An edit after publishing"; answer 8).

An edit after publishing asks no question before its round: one batch of the
three kinds after its round, then the one read, then the save (`review-panel`
§8, **An edit after publishing**). `start`'s **Closing an open finding** asked
the owner's question first, before the edit. Now it goes in the edit's batch,
and §8 **Open findings** and `start` say one thing about when such a finding is
closed: at the save, in each of the three cases round 2 of #1011 found the first
fix failing (split out of #966's pull request #1011):

- an ordinary spec: one round, the batch, the one read, the save;
- a spec under its safety rules whose edit round is otherwise clean: the
  question counts as the first round's, so a round follows the batch;
- an answer that changes nothing after the round: no one read runs, and the
  save still closes it.

Read as a text contract through `tests/kit_text.py`'s shared readers (seam 1).
"""

from changelog_notes import entry
from kit_text import START, _between, _bullet, _planning_para, _read, _sentence, _spec_step_3

ASKED = "edit's batch"
CLOSED = "closed when the edited body is saved"


def _section_8() -> str:
    return _planning_para("Open findings.")


def _start() -> str:
    return _bullet(_spec_step_3(), "Closing an open finding")


def _places() -> dict[str, str]:
    return {"§8 Open findings": _section_8(), "start": _start()}


# --- asked in the edit's batch, after its round (answer 8) ------------------------


def test_start_asks_the_owner_s_question_in_the_edit_s_batch_after_its_round():
    s = _sentence(_start(), ASKED)
    assert "the owner's" in s, s
    assert "after its round, never before it" in s, s
    assert "**An edit after publishing**" in s, s
    # The old order (the owner's answer first, the edit after it) is gone.
    b = _start()
    assert "answer comes first" not in b and "the edit follows it" not in b


def test_section_8_asks_it_in_the_edit_s_batch_as_start_does():
    for where, text in _places().items():
        s = _sentence(text, ASKED)
        assert "after its round, never before it" in s, where
    # §8's edit asks no question before its round, and its batch follows the round.
    edit = _planning_para("An edit after publishing")
    assert "It asks no decision question before its round." in edit


# --- one rule for when it is closed ------------------------------------------------


def test_section_8_and_start_say_one_thing_about_when_it_is_closed():
    s8, start = (_sentence(text, CLOSED) for text in _places().values())
    assert s8 == start, (s8, start)
    # What keeps it open: left open, the one read finding the answer's change
    # wrong, or under its safety rules the edit's last round finding it again.
    assert "unless they left it open or unanswered" in s8, s8
    assert "the one read found what their answer changed wrong" in s8, s8
    assert "under its safety rules, the edit's last round found it again" in s8, s8
    # A finding whose question isn't the owner's keeps the edit's round's rule.
    for where, text in _places().items():
        assert "once the edit's one round" in text, where


def test_the_edit_s_round_closes_only_a_finding_whose_question_isn_t_the_owner_s():
    # Round 1 of #1012, finding 7: the round's rule closed an owner's question
    # before the batch asked it, so **Leave them open** left it closed. Both
    # places' first sentence and §8 **An edit after publishing**'s close by the
    # round take only a finding whose question isn't the owner's; the owner's
    # closes at the save, as **Open findings** says.
    for where, text in _places().items():
        first = _sentence(text, "once the edit's one round")
        assert "question isn't the owner's" in first, (where, first)
    by_round = _sentence(_planning_para("An edit after publishing"), "confirms fixed")
    assert "question isn't the owner's" in by_round, by_round
    assert "**Open findings**" in by_round, by_round
    # The owner's question left open keeps it open at the save.
    for where, text in _places().items():
        assert "unless they left it open or unanswered" in _sentence(text, CLOSED), where


def test_add_to_an_existing_issue_closes_by_the_round_only_a_finding_whose_question_isn_t_the_owner_s():
    # Round 2 of #1012, finding 5: **Add to an existing issue**'s step 3 still
    # closed any finding the edit's round confirmed fixed, so an owner's question
    # whose answer the one read found wrong was closed there, where §8 **Open
    # findings** and **Closing an open finding** keep it open. Its sentence now
    # takes only a finding whose question isn't the owner's, and sends the
    # owner's to **Closing an open finding**.
    add = _between(_read(START), "\n**Add to an existing issue:**\n", "\n## ")
    s = _sentence(add, "confirms fixed")
    assert "question isn't the owner's" in s, s
    assert "the owner's, as **Closing an open finding** says" in s, s


def test_an_owner_s_question_the_batch_names_as_dropped_closes_at_the_save():
    # Round 1 of #1012, finding 8: a question the batch's check drops (the draft
    # no longer holds what it quotes) is not open, yet it had no answer to close
    # it, so it went on holding its tickets. The save closes it, in both places
    # alike; one left open or unanswered still stays open.
    assert "one the batch's post names as dropped is not" in _section_8()
    for where, text in _places().items():
        s = _sentence(text, CLOSED)
        assert "dropped" in s and "batch's post" in s, (where, s)
        assert "unless they left it open or unanswered" in s, (where, s)


def test_an_ordinary_spec_s_finding_closes_at_the_save_after_the_one_read():
    # Case 1: one round, the batch, the one read, the save. The close names the
    # save, which comes after the one read (§8, **An edit after publishing**).
    edit = _planning_para("An edit after publishing")
    order = [edit.index(w) for w in ("run its round", "one batch", "the one read", "saved after it")]
    assert order == sorted(order), order
    for where, text in _places().items():
        assert "saved with their answer" in _sentence(text, CLOSED), where


def test_under_its_safety_rules_a_round_always_follows_the_batch():
    # Case 2: an edit round otherwise clean. The question counts as one of its
    # first round's findings whose question goes to its batch, as the request's
    # do, so that round isn't clean and the next one reads the answer.
    for where, text in _places().items():
        s = _sentence(text, "first round's findings")
        assert "under its safety rules" in s, where
        assert "first round's findings whose question goes to its batch, as the request's are" in s, where
        assert "so the next round reads the answer" in s, where
    blocks = _sentence(_planning_para("What blocks."), "a finding whose question goes to its batch counts")
    assert "safety rules" in blocks and "next round runs and reads the answers" in blocks, blocks
    request = _sentence(_planning_para("An edit after publishing"), "request's three kinds")
    assert "first round's findings whose question goes to its batch" in request, request


def test_an_answer_that_changes_nothing_still_closes_it():
    # Case 3: no one read runs when nothing changed since the last round, so the
    # save closes it, not a read.
    for where, text in _places().items():
        s = _sentence(text, CLOSED)
        assert "with nothing changed since the last round, no read runs, and the save closes it all the same" in s, where
    one_read = _planning_para("One read after the last round.")
    assert "With nothing changed since the last round, there is no read" in one_read


# --- the changelog -----------------------------------------------------------------


def test_the_changelog_notes_it_with_the_words_read_on_each_path():
    note = entry("#1012")
    for words in ("Closing an open finding", "Open findings", "batch", "answer 8"):
        assert words in note, words
    for path in ("a quick ticket", "a spec", "building a ticket", "a run"):
        assert path in note, path
    assert "tests/test_closing_open_finding.py" in note
