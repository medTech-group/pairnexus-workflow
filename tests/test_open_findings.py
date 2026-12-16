"""#898 (ADR 0003, item 3): a ticket waits only when an open planning finding
names it, and `workflow ready` stops noting every ticket of a spec. The kit's
text: `start`, `next`, the conductor, `review-panel` §8 and `docs/charter.md`
(the CLI is in tests/test_ready_spec_note.py and tests/test_spec_review_record.py)."""

import re
import shlex
import subprocess
from datetime import date

from changelog_notes import entry, since_0110
from kit_text import _between, _flatten, _lead as _lead_in, _planning, _read, _spec_step_3
from workflow import cli, issues, reviews

START = "skills/start/SKILL.md"
NO_READ = '"spec #<n>: no review has read its current body"'
OLD = '"spec #<n> has no clean review: check it before building"'


def _lead(name: str) -> str:
    """§8's paragraph (with its list) that opens with the bold `name`, flattened."""
    return _flatten(_lead_in(_planning(), name))


def _start() -> str:
    return _flatten(_read(START))


def _spec_step_2() -> str:
    """`start`'s Spec path, step 2 (the spec), flattened."""
    return _flatten(_between(_read(START), "2. **The spec.**", "\n3. **The tickets.**"))


def _bullet(text: str, lead: str) -> str:
    """A flattened text's bullet opening with the bold `lead`, up to the next bullet."""
    start = f"- **{lead}"
    assert text.count(start) == 1, f"one bullet opens with **{lead}"
    return text.split(start, 1)[1].split(" - **", 1)[0]


# --- start: "Open findings", the hold, an edit's round, closing one --------------


def test_start_posts_open_findings_as_one_comment():
    b = _bullet(_spec_step_2(), "Open findings.")
    assert 'headed "Open findings"' in b and "one comment on the spec's issue" in b
    for part in ("its kind", "the lines it quotes", "the acceptance criteria it touches", "touches no criterion"):
        assert part in b, part
    assert "With none open, no comment" in b
    assert "The handover says the same in short" in b
    # Not part of the body, so it never changes what a record is keyed to.
    assert "never part of the body" in b and "the body a record is keyed to" in b


def test_start_holds_only_the_tickets_a_finding_names():
    b = _bullet(_spec_step_3(), "A finding the planning review left open")
    assert "holds only the build tickets it names" in b
    assert "A finding that touches no criterion holds all the spec's tickets" in b
    assert "Every other ticket of the spec is published `ready-for-agent`" in b
    # Held as the breakdown check holds a ticket: needs-info, and a section with "Open:" lines.
    assert "`needs-info` in place of `ready-for-agent`" in b and "`## Planning review` section" in b
    assert "\"Held back by spec #<spec>'s planning review: settled through `/start`, not by triage\"" in b
    assert 'starting "Open:"' in b
    # Published with the rest, in the breakdown's post.
    step_3 = _spec_step_3()
    assert "each ticket held back with its `## Planning review` section" in step_3
    assert "which get `needs-info` and their section" in step_3


def test_start_says_an_edit_s_round_holds_published_tickets_the_same_way():
    b = _bullet(_spec_step_3(), "An edit's round holds tickets too.")
    assert "one round of an edit after publishing leaves a finding of the six kinds open" in b
    assert '"Open findings" comment' in b
    assert "published tickets it names that aren't claimed or built" in b
    # And where an edit is made.
    add = _flatten(_between(_read(START), "**Add to an existing issue:**", "\n## 5."))
    assert '"Open findings" and holds the tickets it names' in add


def test_start_says_how_a_finding_is_closed():
    b = _bullet(_spec_step_3(), "Closing an open finding")
    assert "closed by an edit to the spec that fixes it, once the edit's one round confirms it" in b
    # #1012: the owner's question goes in the edit's batch, after its round (answer 8).
    assert "When the question is the owner's, it is asked in the edit's batch, after its round" in b
    assert 'take its "Open:" line out' in b
    assert 'no "Open:" line left in either section (`## Breakdown check` or `## Planning review`) gets `ready-for-agent` in place of `needs-info`' in b
    assert 'Edit the "Open findings" comment to match' in b
    # Offered where "Settling a held-back ticket" is offered today.
    (row,) = [l for l in _read(START).splitlines() if l.startswith("| A build ticket held back")]
    assert "`## Planning review`" in row and '"Closing an open finding"' in row and "Settling a held-back ticket" in row
    # Held items and sorting know the planning review's hold too.
    text = _start()
    assert "held back by the breakdown check or the planning review (its row under \"Carrying on\"" in text
    assert "A build ticket held back by the breakdown check or the planning review (step 4" in text


# --- the one read after the last round, and its record --------------------------


def test_section_8_describes_the_one_read_and_its_checker_record():
    read = _lead("One read after the last round.")
    assert "`planning-checker` reads once what changed since the last round's body, and asks nothing" in read
    # #965: the new "Decided for you" lines and the batch's answers too, and no re-read's fixes.
    assert "that round's fixes, the notes it corrects" in read and "re-read" not in read
    assert "What it finds wrong the session fixes and lists in the handover, marked open" in read
    assert "`--reviewers checker`" in read and "`--clean` when the read found nothing wrong" in read
    assert "With nothing changed since the last round, there is no read and no extra record" in read
    records = _lead("Records:")
    assert "--reviewers checker" in records and "`checker` is recorded alone, and only on a spec record" in records
    assert "It counts as a read of that body" in records


def test_start_describes_the_one_read_and_its_checker_record():
    b = _bullet(_spec_step_2(), "One read after the last round.")
    assert "`planning-checker` reads once what changed since the last round's body, and asks nothing" in b
    assert "What it finds wrong you fix and list in the handover, marked open" in b
    assert "With nothing changed since the last round, there is no read" in b
    assert "last the one read's record, with `--reviewers checker`" in _spec_step_2()


def test_the_one_read_diffs_a_copy_kept_before_the_last_round_s_fixes(tmp_path):
    """The last round's fixes go into its own `spec.md` (**Records**), so the one read's
    `since.md` comes from a copy of that body kept before them, never from the fixed file
    against itself, which would leave no `since.md`, no read and no `checker` record."""
    from test_planning_rounds import SPEC, _since_md

    read = _lead("One read after the last round.")
    assert "with the last round's `spec.md` and the body about to be published" not in read
    assert "`/tmp/plan-check-<issue>-after/round.md`" in read and "never over the round's own `since.md`" in read
    records = _lead("Records:")
    (keep,) = re.findall(r"`(mkdir -p /tmp/plan-check-<issue>-after && cp [^`]*)`", records)
    assert records.index(keep) < records.index("make the fixes in that same `spec.md`")
    assert "before anything changes its `spec.md`" in records
    # `start` says the same in short.
    b = _bullet(_spec_step_2(), "One read after the last round.")
    assert "a copy of the last round's `spec.md`, kept once its record is written and before its fixes" in b
    # The scenario: round 3, the last, isn't clean; its fixes are made in its own spec.md.
    r3, after, root = tmp_path / "review-spec-r3", tmp_path / "plan-check-after", tmp_path / "root"
    r3.mkdir(), root.mkdir()
    (r3 / "spec.md").write_text(SPEC, encoding="utf-8")
    command = keep.replace("/tmp/plan-check-<issue>-after", shlex.quote(str(after))).replace("/tmp/review-<issue>-spec-r<n>/", shlex.quote(f"{r3}/"))
    assert subprocess.run(["bash", "-c", command], cwd=root).returncode == 0
    (r3 / "spec.md").write_text(SPEC.replace("Sent by email.", "Sent by text message."), encoding="utf-8")
    _since_md(after, after / "round.md", r3 / "spec.md", cwd=root)
    since = (after / "since.md").read_text(encoding="utf-8")
    assert "-Sent by email." in since and "+Sent by text message." in since
    assert not (r3 / "since.md").exists()


def test_the_checker_record_command_in_section_8_runs(tmp_path, capsys, monkeypatch):
    (tmp_path / ".claude/workflow").mkdir(parents=True)
    (tmp_path / ".claude/workflow/profile.toml").write_text('[project]\nname = "demo"\nrepo = "acme/demo"\n')
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    (command,) = re.findall(r"`(WF review-record [^`]*--reviewers checker[^`]*)`", _read("skills/review-panel/SKILL.md"))
    published = tmp_path / "published.md"
    published.write_text("## Problem Statement\n\nNotes are lost.\n", encoding="utf-8")
    words = shlex.split(command.split(" > ", 1)[0])
    args = [str(published) if w.endswith("/published.md") else "3" if w == "<n>" else w for w in words[2:]]
    assert cli.main(["review-record", *args]) == 0
    (r,) = reviews.records_in(capsys.readouterr().out)
    assert (r.kind, r.reviewers, r.round, r.clean) == ("spec", ("checker",), 3, True)


# --- the one round under the new rule --------------------------------------------


def test_section_8_gives_the_one_round_under_the_new_rule_outside_the_limit():
    rounds = _lead("Rounds:")
    assert "the one round under the new rule" in rounds
    assert "whose last round under the old rule" in rounds and "wasn't clean gets one whole-document round" in rounds
    assert "which doesn't count toward the limit" in rounds
    assert "never run unasked" in rounds
    assert "Its record, clean or not, lifts that note" in rounds
    # A draft whose rounds were used up gets it too.
    assert "a draft whose rounds were used up" in rounds
    assert "a draft whose rounds were used up under the old rule" in _spec_step_2().lower()


def test_start_and_next_offer_the_one_round_where_the_old_note_shows():
    for rel in (START, "skills/next/SKILL.md"):
        text = _flatten(_read(rel))
        assert 'Where "has no clean review" shows' in text, rel
        assert "**Review it under the new rule**" in text, rel
        assert "never run unasked" in text and "doesn't count toward its rounds" in text, rel
        assert "Its record, clean or not, lifts" in text, rel


# --- what each note means, and what lifts it -----------------------------------


def test_section_8_says_what_each_note_means_and_no_longer_that_a_not_clean_spec_reads_as_unreviewed():
    p = _flatten(_planning())
    assert "A spec whose last round wasn't clean is fixed and published all the same, and the handover says it reads as unreviewed" not in p
    assert "until a clean round on its current body is posted" not in p
    records = _lead("Records:")
    assert NO_READ in records and "which a round or the one read on that body lifts" in records
    assert OLD in records and "which the one round under the new rule lifts" in records
    assert "no note, since its open findings hold the tickets they name" in records


def test_start_next_the_conductor_and_the_charter_say_what_each_note_means():
    start = _start()
    assert NO_READ in start and "A round on that body, or the one read after the last round, lifts it" in start
    assert OLD in start and "The one round under the new rule lifts it" in start
    nxt = _flatten(_read("skills/next/SKILL.md"))
    assert NO_READ in nxt and "A round on that body, or the one read after the last round" in nxt and "lifts it" in nxt
    assert OLD in nxt and "The one round under the new rule lifts it" in nxt
    assert "gives no note: its open findings hold the tickets they name" in nxt
    conductor = _flatten(_read("skills/conductor/SKILL.md"))
    assert NO_READ in conductor and "a round or the one read after the last round on that body lifts it" in conductor
    assert OLD in conductor and "the one round under the new rule lifts it" in conductor
    charter = _flatten(_read("docs/charter.md"))
    assert NO_READ in charter and "lifted by a round or the one read after the last round on that body" in charter
    assert OLD in charter and "lifted by the one round under the new rule" in charter
    # A not-clean spec under the new rule gives no note anywhere: its findings hold their tickets.
    for text in (start, conductor, charter):
        assert "last round under the new rule wasn't clean" in text


# --- the changelog --------------------------------------------------------------


def _note(log: str | None = None) -> str:
    return _flatten(entry("#898", since_0110(log)))


def _check_note(note: str) -> None:
    assert "`SPEC_FINDINGS_SINCE`" in note
    # The release that brings this in has set the second cutoff to its own date (#940).
    assert "`SPEC_FINDINGS_SINCE` is set to this release's date, 2026-12-10" in note
    assert "The release that brings this in sets the second cutoff to its own date" not in note
    assert 'a spec noted "no clean review" keeps the note until its one round under the new rule' in note
    assert "--reviewers checker" in note and '"Open findings"' in note
    assert "tests/test_open_findings.py" in note


def test_the_changelog_notes_it_under_unreleased_with_the_line_for_the_release():
    # `since_0110` reads from "## Unreleased" down, and `entry` finds the note there.
    _check_note(_note())


def test_the_changelog_note_is_found_after_a_release_moves_it():
    # A release puts its version heading straight under "## Unreleased" and the notes under it (#940).
    log = _read("CHANGELOG.md").replace("## Unreleased\n", "## Unreleased\n\n## 0.1.24\n", 1)
    assert "## Unreleased\n\n## 0.1.24\n" in log
    _check_note(_note(log))


def test_the_release_set_the_second_cutoff_to_its_own_date():
    assert issues.SPEC_FINDINGS_SINCE == date(2026, 12, 10)
