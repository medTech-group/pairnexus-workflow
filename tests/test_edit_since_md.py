"""#915: an edit's planning round compares the edited spec with a body a round read.

#897 gave an edit after publishing one round. Until this ticket, that round read
the whole document, because no body to compare the edit with was safe:

- the body "as published before the edit" is gone once the guided start has saved
  the edit, or once the owner has edited the spec on GitHub;
- the published body can hold text no round read: the fixes made after a last round
  that wasn't clean, read only by the one read after it (`--reviewers checker`).

Now the edit's round gets `since.md` only against the body the spec's last spec
record from a round names (its `body=`, a record whose reviewers aren't `checker` alone), saved
before the edit is saved and checked by its hash; with no such body at hand, no
`since.md` is written and the round reads the whole document.

Example: round 3's record names body `aaa`. The session saves the published body
before saving the edit: it hashes to `aaa`, so `since.md` holds only the edit's
passages. Had the owner edited the spec on GitHub first, it would hash to something
else, and the round would read the whole document.

Read as a text contract on `review-panel` §8 **An edit after publishing** and the
guided start's three edit places, by bold lead with `tests/kit_text.py`'s helpers,
plus the hash check run for real with `workflow review-record`."""

import re
import subprocess
import sys

from changelog_notes import entry, since_0110
from conftest import KIT
from kit_text import _between, _flatten, _lead, _planning, _read

EDIT = "An edit after publishing"
START = "skills/start/SKILL.md"
SAVED = "/tmp/review-<spec>-before.md"


def _edit() -> str:
    return _flatten(_lead(_planning(), EDIT))


# --- §8: the edit's one round, on its change ------------------------------------


def test_the_edit_gets_one_round_on_its_change_and_no_second():
    edit = _edit()
    assert "one round, whatever rounds the spec has had" in edit
    assert "on its change" in edit
    assert "No second round follows it" in edit
    # Still unreviewed until that round is recorded.
    assert "reads as unreviewed until that round is recorded" in edit


def test_the_edit_s_since_md_is_built_only_against_a_body_a_round_read():
    edit = _edit()
    # The edit's round is given `since.md` now, against a body a round read.
    assert "`since.md` only against a body a round read" in edit
    # That body is the one the spec's last spec record from a round names, by its hash.
    assert "`body=`" in edit
    assert "the spec's last spec record from a round" in edit
    # The one read after a last round is no round: its record is left out.
    assert "reviewers aren't `checker` alone" in edit
    # Only records from an account with write access name it.
    assert "an account with write access" in edit
    # Saved before the edit is saved, as GitHub returns it, and hashed as **Records** does.
    assert "before the edit is saved" in edit
    assert SAVED in edit
    assert "--jq .body" in edit
    assert "print its hash as **Records** does" in edit
    # Then it stands as the round before's `spec.md` in the inputs' recipe.
    assert "the round before's `spec.md` in **The inputs**' recipe" in edit


def test_with_no_such_body_no_since_md_is_written_and_the_round_reads_the_whole_document():
    edit = _edit()
    otherwise = edit.split("Otherwise", 1)[1].split(". ", 2)
    otherwise = ". ".join(otherwise[:2])
    assert "write no `since.md`" in otherwise
    assert "reads the whole document, as round 1 does" in otherwise
    # The cases the reviews of #912 found: an edit on GitHub, fixes after a round
    # (read by no round), a body saved after the edit, and no record at all.
    assert "no such record" in otherwise
    assert "on GitHub" in otherwise
    assert "fixes made after its round" in otherwise
    assert "saved after the edit" in otherwise


def test_the_whole_read_is_said_only_of_an_edit_with_no_since_md():
    """A whole read stated on its own would contradict the round on `since.md` (round 1, #915)."""
    edit = _edit()
    assert "write no `since.md`: its round then reads the whole document, as round 1 does" in edit
    assert "Its round reads the whole document" not in edit


def test_with_a_finding_open_no_since_md_is_written():
    """A round on `since.md` reads the rest only against `previous.md`'s findings, and an
    edit's round has none: on its change alone it would close an open finding it never
    re-read (round 1, #915). So `since.md` needs the body matched and no finding open."""
    edit = _edit()
    # Let through: the body matches and no finding is open.
    matched = edit.split("When it matches", 1)[1].split(". ", 1)[0]
    assert "and no finding is open (**Open findings**)" in matched
    assert "that file is the round before's `spec.md`" in matched
    # Refused: an open finding sends the round to the whole document.
    otherwise = edit.split("Otherwise", 1)[1].split(". ", 1)[0]
    assert "an open finding" in otherwise
    assert "write no `since.md`" in otherwise
    note = _flatten(entry("#915", since_0110()))
    assert "no finding is open" in note


def test_a_last_round_that_wasn_t_clean_gets_no_since_md():
    """A spec whose last round, under the old rule, wasn't clean has no "Open findings"
    comment, and its body can be unchanged since. On its change alone, the edit's round
    would re-read none of that round's findings, and its clean record would lift `workflow
    ready`'s "has no clean review" note (round 2, #915). So `since.md` needs that round clean."""
    edit = _edit()
    # Let through: the matched record's round was clean.
    matched = edit.split("When it matches", 1)[1].split(". ", 1)[0]
    assert "that round was clean and no finding is open" in matched
    assert "that file is the round before's `spec.md`" in matched
    # Refused: a last round that wasn't clean sends the round to the whole document.
    otherwise = edit.split("Otherwise", 1)[1].split(". ", 1)[0]
    assert "a last round that wasn't clean" in otherwise
    assert "write no `since.md`" in otherwise
    note = _flatten(entry("#915", since_0110()))
    assert "that round was clean and no finding is open" in note
    assert "that round wasn't clean" in note


def test_the_body_s_record_is_called_a_spec_record_never_a_round_record():
    """In §8 a "round record" is a pull request's `--kind round` record, which has no
    `body=`: the record the saved body is checked against is a spec record (round 1, #915)."""
    assert "last round record" not in _edit()
    note = _flatten(entry("#915", since_0110()))
    assert "last round record" not in note
    assert "the spec's last spec record from a round" in note


def test_the_inputs_still_send_an_edit_with_no_since_md_to_a_whole_read():
    inputs = _flatten(_lead(_planning(), "The inputs,"))
    assert "For an edit after publishing (**An edit after publishing**)" in inputs
    assert "the round reads the whole document, as round 1 does" in inputs


def test_the_inputs_take_an_edit_s_round_before_only_from_a_body_let_through_there():
    """The last round's own `spec.md` can hold fixes made after its record, which no round
    read: for an edit, the inputs defer to **An edit after publishing** (round 1, #915), and
    to every condition there, not the hash's match alone: an open finding or a last round
    that wasn't clean leaves no body for the recipe (round 2, #915)."""
    inputs = _flatten(_lead(_planning(), "The inputs,"))
    edit = inputs.split("For an edit after publishing (**An edit after publishing**)", 1)[1].split(";", 1)[0]
    assert "the round before's `spec.md` is only a body let through there, and with none" in edit
    assert "matched" not in edit
    assert "write neither" in edit
    assert "when the round before's `spec.md` is gone" not in inputs


# --- the guided start's three edit places keep the body first -------------------


def _start() -> str:
    return _read(START)


def _places() -> dict[str, str]:
    text = _start()
    flat = _flatten(text)
    return {
        "Edit the spec first": _between(flat, "- **Edit the spec first**:", " - **Stop here**"),
        "Add to an existing issue": _flatten(
            _between(text, "**Add to an existing issue:**", "\n4. A ticket already built")
        ),
        "Changing course": _flatten(
            _between(text, "- **A spec or ticket to change after it's published:**", "removing `ready-for-agent`")
        ),
    }


def test_each_edit_place_in_start_saves_the_published_body_before_the_edit_is_saved():
    for where, part in _places().items():
        assert "body as published before the edit is saved" in part, where
        assert "§8, **An edit after publishing**" in part, where


def test_add_to_an_existing_issue_saves_the_body_in_the_step_that_edits_it():
    """Step 3's round needs the body as it was, so step 2, which saves the edit, saves it first."""
    step_2 = _flatten(_between(_start(), "**Add to an existing issue:**\n", "\n## ")).split(" 2. ", 1)[1].split(" 3. ", 1)[0]
    assert step_2.startswith("Edit it on yes")
    assert "saving a spec's body as published before the edit is saved" in step_2


def test_start_s_edit_places_leave_when_the_round_reads_only_its_change_to_section_8():
    """§8 alone says when an edit's round reads only its change: an open finding, for one,
    sends it to the whole document, so a place in start that says "on its change" when the
    body is saved first answers differently from §8 (round 2, #915)."""
    for where, part in _places().items():
        assert "on its change" not in part, where


def test_changing_course_says_an_edit_made_on_github_gets_a_whole_read():
    course = _places()["Changing course"]
    assert "an edit made on GitHub gets a round on the whole document" in course


# --- the hash check, run for real ----------------------------------------------

BODY = (
    "# Booking reminders\n\n## What to build\n\nA reminder the day before each booking.\n\n"
    "Sent by email.\n\n## Acceptance criteria\n\n- [ ] A booking made today gets its reminder tomorrow.\n"
)
FOOTER = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_"


def _hash_command() -> str:
    """**Records**' command that prints a body's hash, as written."""
    records = _lead(_planning(), "Records:")
    found = re.findall(r"WF review-record --kind spec --round 1 --body (\S+) --reviewers spec --clean \| grep -o 'body=\[0-9a-f\]\*'", records)
    assert found, "Records prints a body's hash"
    return "review-record --kind spec --round 1 --body {} --reviewers spec --clean"


def _record_body(path, reviewers="spec,correctness") -> str:
    out = subprocess.run(
        [sys.executable, "-B", str(KIT / "scripts" / "workflow.py"), "review-record", "--kind", "spec",
         "--round", "3", "--body", str(path), "--reviewers", reviewers, "--clean"],
        capture_output=True, text=True, check=True,
    ).stdout
    return re.search(r"body=[0-9a-f]+", out).group(0)


def _printed_hash(path) -> str:
    args = _hash_command().format(path).split()
    out = subprocess.run(
        [sys.executable, "-B", str(KIT / "scripts" / "workflow.py"), *args],
        capture_output=True, text=True, check=True,
    ).stdout
    found = re.findall(r"body=[0-9a-f]*", out)
    assert len(found) == 1
    return found[0]


def test_the_published_body_matches_its_round_s_record_footer_and_all(tmp_path):
    """The body saved from GitHub carries a cloud session's footer; the hash leaves it out,
    so a body no one edited since its round matches that round's record."""
    round_spec = tmp_path / "spec.md"
    round_spec.write_text(BODY, encoding="utf-8")
    saved = tmp_path / "before.md"
    saved.write_text(BODY + FOOTER, encoding="utf-8")
    assert _printed_hash(saved) == _record_body(round_spec)


def test_a_body_edited_on_github_since_the_round_does_not_match(tmp_path):
    round_spec = tmp_path / "spec.md"
    round_spec.write_text(BODY, encoding="utf-8")
    saved = tmp_path / "before.md"
    saved.write_text(BODY.replace("Sent by email.", "Sent by text message.") + FOOTER, encoding="utf-8")
    assert _printed_hash(saved) != _record_body(round_spec)


# --- the changelog --------------------------------------------------------------


def test_the_changelog_notes_it_under_unreleased():
    note = _flatten(entry("#915", since_0110()))
    assert "`since.md`" in note
    assert "whole document" in note
    assert "`VERSION` is unchanged" in note
    assert "tests/test_edit_since_md.py" in note
