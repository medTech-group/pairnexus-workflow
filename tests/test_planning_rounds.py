"""#897: planning rounds after the first read what changed, a document gets its
rounds once in its life, and an edit after publishing gets one round (ADR 0003,
item 2; parent #363). Read as a text contract on `review-panel` §8, the flow and
the guided start, by bold lead as `tests/test_planning_six_kinds.py` reads them:
each test checks what a part says, not its exact wording."""

import re
import shlex
import subprocess

from changelog_notes import entry
from kit_text import PANEL, between as _between, flatten as _flatten, lead, planning as _planning, read as _read

START = "skills/start/SKILL.md"


def _lead(name: str) -> str:
    """§8's paragraph (with its list) that opens with the bold `name`, flattened."""
    return _flatten(lead(_planning(), name))


# --- §8: what a later round is given ------------------------------------------


def test_section_8_s_opening_says_planning_reviews_get_their_own_since_files():
    opening = _flatten(_planning().split("\n**The inputs,**", 1)[0])
    assert "no `rule.md`, `bar.md` or `since.patch`" not in opening
    assert "no `rule.md` or `bar.md`" in opening
    assert "`since.md`" in opening and "`since.patch`" in opening and "**The inputs**" in opening


def _since_input() -> str:
    inputs = _lead("The inputs,")
    found = [b for b in inputs.split(" - ") if "`since.md`" in b]
    assert len(found) == 1, "one input names `since.md`"
    return found[0]


def test_a_later_round_is_given_since_md_or_since_patch():
    since = _since_input()
    assert "from round 2" in since
    assert "`since.patch`" in since and "pull request" in since
    # What goes in it: the changed passages, each under the heading it sits in.
    assert "each under the heading it sits in" in since
    assert "since the round before" in since
    # The whole document is still given, to read around the change.
    assert "still given" in since and "read around the change" in since
    # How to write each: a recipe, and section 1's for a pull request.
    assert "diff -U3 -F '^#'" in since
    assert "section 1's `since.patch`" in since
    # When it can't be written, the round reads the whole document.
    assert "as round 1 does" in since


def test_round_1_reads_the_whole_document():
    since = _since_input()
    assert "Round 1 reads the whole document" in since or "round 1 reads the whole document" in since


# --- §8: the since.md recipe, run for real --------------------------------------

BEFORE = "<the round before's spec.md>"
AFTER = "<this round's spec.md>"


def _since_md(scratch, before, after) -> subprocess.CompletedProcess:
    """§8's `since.md` recipe as written, run through bash in `scratch` on two spec files."""
    found = re.findall(r"`(diff -U3 -F [^`]*)`", _since_input())
    assert len(found) == 1, "one `since.md` recipe"
    recipe = found[0]
    assert BEFORE in recipe and AFTER in recipe
    command = recipe.replace(BEFORE, shlex.quote(str(before))).replace(AFTER, shlex.quote(str(after)))
    return subprocess.run(["bash", "-c", command], cwd=scratch, capture_output=True, text=True)


SPEC = (
    "# Booking reminders\n\n## What to build\n\nA reminder the day before each booking.\n\n"
    "Sent by email.\n\nOne line of text.\n\nNo more.\n\n"
    "## Acceptance criteria\n\n- [ ] A booking made today gets its reminder tomorrow.\n"
)


def test_since_md_holds_each_change_under_the_heading_it_sits_in(tmp_path):
    before, after = tmp_path / "r1-spec.md", tmp_path / "r2-spec.md"
    before.write_text(SPEC, encoding="utf-8")
    after.write_text(SPEC.replace("Sent by email.", "Sent by text message."), encoding="utf-8")
    _since_md(tmp_path, before, after)
    since = (tmp_path / "since.md").read_text(encoding="utf-8")
    # diff exits 1 when they differ, and the recipe keeps since.md then.
    hunks = [line for line in since.splitlines() if line.startswith("@@")]
    assert len(hunks) == 1 and hunks[0].endswith("@@ ## What to build"), hunks
    assert "-Sent by email." in since and "+Sent by text message." in since


def test_since_md_is_never_left_empty_or_from_a_failed_run(tmp_path):
    """The same body twice (diff exits 0), or a file gone (diff exits 2): no `since.md`,
    so the round reads the whole document, as round 1 does."""
    before, after = tmp_path / "r1-spec.md", tmp_path / "r2-spec.md"
    before.write_text(SPEC, encoding="utf-8")
    after.write_text(SPEC, encoding="utf-8")
    _since_md(tmp_path, before, after)
    assert not (tmp_path / "since.md").exists()
    _since_md(tmp_path, tmp_path / "gone-spec.md", after)
    assert not (tmp_path / "since.md").exists()
    since = _since_input()
    assert "any other exit (the same text, or a failure) leaves none" in since


# --- §8: what a later round reports on ----------------------------------------


def test_both_briefs_say_what_a_later_round_reports_on():
    later = _lead("A later round's briefs")
    assert "both briefs" in later
    assert "what it cites" in later
    assert "report findings on the changed text" in later
    assert "on unchanged text only where the change makes it wrong" in later
    assert "a contradiction it creates" in later and "an answer it drops" in later
    # It sits with the reviewers, before what blocks.
    p = _planning()
    assert p.index("**The reviewers,**") < p.index("**A later round's briefs") < p.index("**What blocks.**")


def test_a_later_round_still_reads_the_whole_document_for_earlier_findings_and_new_answers():
    """A finding the session disagreed with and left in place still counts (**What blocks**),
    and an answer posted since the round before may be missing where no text changed: a
    later round reads the whole document for both, so neither is lost to its narrower scope."""
    later = _lead("A later round's briefs")
    assert "each finding of the six kinds `previous.md` lists" in later
    assert "reporting again, with its kind, one still there" in later
    assert "each answer posted since the round before, which the brief names" in later
    assert "reporting one the document drops or changes" in later
    assert "whatever changed" in later
    # The Correctness reviewer's file says the same where it names `since.md`.
    text = _flatten(_read("agents/correctness-reviewer.md"))
    item = text.split("- in a planning review, from round 2:", 1)[1].split(" - ", 1)[0]
    assert "each finding of the six kinds `previous.md` lists" in item
    assert "each answer posted since the round before" in item


# --- §8: the limit counts once ------------------------------------------------


def test_the_limit_counts_once_in_a_document_s_life():
    rounds = _lead("Rounds:")
    assert "`run.review_rounds`" in rounds
    assert "once" in rounds and "whole life" in rounds
    assert "counted from round 1 of its draft" in rounds
    # The round after the limit doesn't run: published or offered with what's open named.
    assert "The round after the limit doesn't run" in rounds
    assert "Anything still open after the last round goes to the owner" in rounds
    # An edit's one round is outside the limit.
    assert "**An edit after publishing**" in rounds and "outside" in rounds


def test_a_later_session_that_can_t_tell_the_count_gives_the_draft_one_whole_round():
    """A draft's records are posted only once the spec is published, so a later session
    (a fresh container) may not know how many rounds the draft had: it gives the draft
    one round reading the whole document, and no more (§8's **Rounds**); the guided
    start's Spec step points there."""
    rounds = _lead("Rounds:")
    # One that can tell goes on from the count; one that can't gets one whole round.
    assert "a draft picked up again in a later session goes on from its last round, never from 1" in rounds
    assert "A later session that can't tell how many rounds the draft has had" in rounds
    assert "gives the draft one round reading the whole document, and no more" in rounds
    text = _flatten(_read(START))
    review = _between(text, "- Review the draft before publishing it:", " - Publish the reviewed text as is")
    assert "even across sessions (§8, **Rounds**)" in review


# --- §8: an edit after publishing ---------------------------------------------


def test_an_edit_after_publishing_gets_one_round_on_its_change():
    edit = _lead("An edit after publishing")
    assert "one round, on its change, whatever rounds the spec has had" in edit
    assert "the next round number" in edit
    assert "No second round follows it" in edit
    assert "named in a comment on the spec's issue" in edit
    # Still unreviewed until that round is recorded.
    assert "reads as unreviewed until that round is recorded" in edit
    # Its `since.md` is the edit against the body as published.
    assert "`since.md`" in edit and "as published before the edit" in edit


def test_an_edit_s_round_has_the_body_before_it_or_reads_the_whole_document():
    """The body as published is saved before the edit is saved, since the edit replaces
    it; an edit made on GitHub has none saved, and an empty `since.md` is never given:
    either way the round reads the whole document (§8's **The inputs**)."""
    edit = _lead("An edit after publishing")
    assert "fetched before the edit is saved" not in edit
    assert "the session saves, as GitHub returns it, before it saves the edit" in edit
    assert "an edit the owner made on GitHub has none, and its round reads the whole document" in edit
    since = _since_input()
    assert "for an edit after publishing, the body saved before it" in since
    assert "when `since.md` comes out empty" in since
    assert "the round reads the whole document, as round 1 does" in since
    # The guided start saves the body before each edit the session saves.
    text = _flatten(_read(START))
    first = _between(text, "**Edit the spec first**:", ";")
    assert "its body as published saved first (`review-panel` §8)" in first
    step = _between(text, "**Add to an existing issue:**", " 3. If it's a spec")
    assert "2. Edit it on yes, a spec's body as published saved first (`review-panel` §8)." in step
    course = _between(text, "- edit it on GitHub, or ask you to;", ";")
    assert "with no second after it, its body as published saved first" in course


def test_each_record_is_for_the_body_its_round_read_around():
    records = _lead("Records:")
    assert "each round's record is for the body that round read around" in records
    assert "never `since.md`" in records


# --- the flow and the guided start say the same ---------------------------------


def _flow() -> str:
    return _read("docs/flow.md")


def test_flow_2_names_the_protected_paths_as_flow_5_does():
    """The room #897's words take in §1 and §2 (the hook's first flow context) is never
    made by renaming a thing: §2 item 4 lists the protected paths in §5's words."""
    flow = _flatten(_flow())
    item_4 = _between(flow, "4. **A change to a protected path**", " 5. **A ticket that fixes")
    assert "the kit, CI config, CODEOWNERS, secrets files)" in item_4
    assert "- protected paths: the kit, CI config, CODEOWNERS, secrets files;" in flow


def test_flow_2_says_an_edit_reads_as_unreviewed_until_its_one_round():
    s2 = _flatten(_between(_flow(), "\n## 2. ", "\n**Checklist:**"))
    assert "an edit after the review makes the spec read as unreviewed until its one round" in s2


def test_flow_s_decision_questions_say_the_rounds_rule():
    dq = _flatten(_between(_flow(), "\n## Decision questions\n", "\n## "))
    bullet = dq.split("**Not the planning review.**", 1)[1].split(" - **", 1)[0]
    assert "Round 1 reads the whole document, later rounds what changed since the round before" in bullet
    assert "at most `run.review_rounds` rounds in its whole life" in bullet
    assert "an edit after publishing one round on its change" in bullet


def test_no_part_of_the_flow_or_start_says_an_edit_gets_rounds():
    for rel in ("docs/flow.md", START, PANEL):
        flat = _flatten(_read(rel))
        assert not re.search(r"edit[^.]*gets? (?:more|further|its own) (?:planning )?rounds", flat), rel


def test_start_s_spec_step_says_the_rounds_rule():
    text = _flatten(_read(START))
    review = _between(text, "- Review the draft before publishing it:", " - Publish the reviewed text as is")
    assert "later rounds what changed since the round before" in review
    assert "at most `run.review_rounds` rounds in its whole life" in review


def test_start_s_edits_get_one_round_on_their_change():
    text = _flatten(_read(START))
    first = _between(text, "**Edit the spec first**:", ";")
    assert "one round, on its change, with no second" in first
    add = _between(text, "If it's a spec, its edited body gets another planning round", ". If its tickets")
    assert "one round, on its change, with no second" in add
    course = _between(text, "a spec you edit gets another planning round", ";")
    assert "one round, on its change, with no second" in course


# --- the changelog -------------------------------------------------------------


def test_the_changelog_notes_it_under_unreleased():
    notes = _read("CHANGELOG.md")
    unreleased = notes.split("## Unreleased", 1)[1].split("\n## ", 1)[0]
    assert "(#897)." in unreleased
    note = _flatten(entry("#897"))
    assert "`since.md`" in note
    assert "draft's earlier rounds count toward its three" in note
    # ADR 0003 gives a draft whose last round under the old rule wasn't clean one
    # whole-document round outside its three: the note never says it gets none.
    assert "gets no further round" not in note
    assert "one round" in note
    assert "tests/test_planning_rounds.py" in note


def test_the_correctness_reviewer_s_file_names_the_planning_since_files():
    text = _flatten(_read("agents/correctness-reviewer.md"))
    item = text.split("- in a planning review, from round 2:", 1)[1].split(" - ", 1)[0]
    assert "`since.md`" in item and "`since.patch`" in item
    assert "on unchanged text only where the change makes it wrong" in item
