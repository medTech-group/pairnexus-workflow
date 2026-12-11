"""#897: planning rounds after the first read what changed, a document gets its
rounds once in its life, and an edit after publishing gets one round (ADR 0003,
item 2; parent #363). Read as a text contract on `review-panel` §8, the flow and
the guided start, by bold lead with `tests/kit_text.py`'s helpers:
each test checks what a part says, not its exact wording."""

import re
import shlex
import subprocess

from changelog_notes import entry, since_0110
from kit_text import PANEL, _between, _flatten, _lead as _lead_in, _planning, _read

START = "skills/start/SKILL.md"


def _lead(name: str) -> str:
    """§8's paragraph (with its list) that opens with the bold `name`, flattened."""
    return _flatten(_lead_in(_planning(), name))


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
SCRATCH = "/tmp/review-<issue>-spec-r<n>/"


def _since_md(scratch, before, after, cwd) -> subprocess.CompletedProcess:
    """§8's `since.md` recipe as written, its scratch directory filled in as `scratch`,
    run through bash in `cwd` (where the session's shell is, never the scratch directory)
    on two spec files."""
    found = re.findall(r"`(diff -U3 -F [^`]*)`", _since_input())
    assert len(found) == 1, "one `since.md` recipe"
    recipe = found[0]
    assert BEFORE in recipe and AFTER in recipe
    command = (
        recipe.replace(BEFORE, shlex.quote(str(before)))
        .replace(AFTER, shlex.quote(str(after)))
        .replace(SCRATCH, shlex.quote(f"{scratch}/"))
    )
    return subprocess.run(["bash", "-c", command], cwd=cwd, capture_output=True, text=True)


def _rounds(tmp_path):
    """Round 1's and round 2's scratch directories, and the repository's root, apart."""
    r1, r2, root = tmp_path / "spec-r1", tmp_path / "spec-r2", tmp_path / "root"
    for d in (r1, r2, root):
        d.mkdir()
    return r1, r2, root


SPEC = (
    "# Booking reminders\n\n## What to build\n\nA reminder the day before each booking.\n\n"
    "Sent by email.\n\nOne line of text.\n\nNo more.\n\n"
    "## Acceptance criteria\n\n- [ ] A booking made today gets its reminder tomorrow.\n"
)


def test_since_md_holds_each_change_under_the_heading_it_sits_in(tmp_path):
    r1, r2, root = _rounds(tmp_path)
    before, after = r1 / "spec.md", r2 / "spec.md"
    before.write_text(SPEC, encoding="utf-8")
    after.write_text(SPEC.replace("Sent by email.", "Sent by text message."), encoding="utf-8")
    _since_md(r2, before, after, cwd=root)
    # Written in this round's scratch directory, wherever the shell runs it from.
    assert list(root.iterdir()) == []
    since = (r2 / "since.md").read_text(encoding="utf-8")
    # diff exits 1 when they differ, and the recipe keeps since.md then.
    hunks = [line for line in since.splitlines() if line.startswith("@@")]
    assert len(hunks) == 1 and hunks[0].endswith("@@ ## What to build"), hunks
    assert "-Sent by email." in since and "+Sent by text message." in since


def test_since_md_is_never_left_empty_or_from_a_failed_run(tmp_path):
    """The same body twice (diff exits 0), or a file gone (diff exits 2): no `since.md`,
    so the round reads the whole document, as round 1 does."""
    r1, r2, root = _rounds(tmp_path)
    before, after = r1 / "spec.md", r2 / "spec.md"
    before.write_text(SPEC, encoding="utf-8")
    after.write_text(SPEC, encoding="utf-8")
    _since_md(r2, before, after, cwd=root)
    assert not (r2 / "since.md").exists()
    _since_md(r2, r1 / "gone.md", after, cwd=root)
    assert not (r2 / "since.md").exists()
    assert list(root.iterdir()) == []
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


# --- §8: an edit after publishing ---------------------------------------------


def test_an_edit_after_publishing_gets_one_round():
    edit = _lead("An edit after publishing")
    assert "one round, whatever rounds the spec has had" in edit
    assert "the next round number" in edit
    assert "No second round follows it" in edit
    assert "named in a comment on the spec's issue" in edit
    # Still unreviewed until that round is recorded.
    assert "reads as unreviewed until that round is recorded" in edit
    # Its round reads the whole document unless a body a round read is at hand (#915:
    # then it gets `since.md` against that body, `tests/test_edit_since_md.py`).
    assert "write no `since.md`: its round then reads the whole document" in edit
    assert "`since.md` only against a body a round read" in edit
    since = _since_input()
    assert "For an edit after publishing (**An edit after publishing**)" in since
    assert "the round reads the whole document, as round 1 does" in since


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
    assert "an edit after publishing one round, outside them" in bullet


def test_no_part_of_the_flow_or_start_says_an_edit_gets_rounds():
    for rel in ("docs/flow.md", START, PANEL):
        flat = _flatten(_read(rel))
        assert not re.search(r"edit[^.]*gets? (?:more|further|its own) (?:planning )?rounds", flat), rel


def test_start_s_spec_step_says_the_rounds_rule():
    text = _flatten(_read(START))
    review = _between(text, "- Review the draft before publishing it:", " - Publish the reviewed text as is")
    assert "later rounds what changed since the round before" in review
    assert "at most `run.review_rounds` rounds in its whole life" in review


def test_start_s_edits_get_one_round():
    text = _flatten(_read(START))
    first = _between(text, "**Edit the spec first**:", ";")
    assert "one round, with no second after it" in first
    add = _between(text, "If it's a spec, its edited body gets another planning round", ". If its tickets")
    assert "one round, with no second after it" in add
    course = _between(text, "a spec you edit gets another planning round", ";")
    assert "one round, with no second after it" in course


# --- the changelog -------------------------------------------------------------


def _note(log: str | None = None) -> str:
    """#897's note, read as tests/changelog_notes.py reads: from "## Unreleased" down,
    so it is found before and after a release moves it under its version."""
    return _flatten(entry("#897", since_0110(log)))


def test_the_changelog_notes_it_under_unreleased():
    note = _note()
    assert "`since.md`" in note
    assert "draft's earlier rounds count toward its three" in note
    # ADR 0003 gives a draft whose last round under the old rule wasn't clean one
    # whole-document round outside its three: the note never says it gets none.
    assert "gets no further round" not in note
    assert "one round" in note
    # An edit after publishing: one round, reading the whole document (§8).
    assert "An edit after publishing gets one round, reading the whole document" in note
    assert "tests/test_planning_rounds.py" in note


def test_the_changelog_note_is_found_after_a_release_moves_it():
    # A release puts its version heading under "## Unreleased" and the notes under it.
    log = _read("CHANGELOG.md").replace("## Unreleased\n", "## Unreleased\n\n## 0.9.9\n", 1)
    assert "`since.md`" in _note(log)


def test_the_correctness_reviewer_s_file_names_the_planning_since_files():
    text = _flatten(_read("agents/correctness-reviewer.md"))
    item = text.split("- in a planning review, from round 2:", 1)[1].split(" - ", 1)[0]
    assert "`since.md`" in item and "`since.patch`" in item
    assert "on unchanged text only where the change makes it wrong" in item
