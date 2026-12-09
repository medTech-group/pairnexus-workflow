"""#901: `build-ticket` files a ticket only above the floor, lists the rest on
the project's one "Known defects" issue, and a ticket a review filed starts no
chain (ADR 0003, item 7). Read as a text contract on `build-ticket` §3, the
conductor, the charter page, the run report and the flow, by bold lead and key
phrase as `tests/test_review_floor.py` reads `review-panel` §10: each test
checks what a part says, not its exact wording."""

import re

from changelog_notes import entry
from test_planning_six_kinds import _between, _flatten, _lead, _read

BUILD = "skills/build-ticket/SKILL.md"
CONDUCTOR = "skills/conductor/SKILL.md"
REPORT = "skills/run-report/SKILL.md"
CHARTER = "docs/charter.md"
FLOW = "docs/flow.md"
MARKER = "<!-- workflow:known-defects -->"


def _review() -> str:
    """`build-ticket` §3, up to §4."""
    return _between(_read(BUILD), "\n## 3. Review it\n", "\n## 4.")


def _known() -> str:
    """The "Known defects" subsection of §3."""
    return _between(_review(), '\n### "Known defects"\n', "\n### ")


def _no_chain() -> str:
    return _flatten(_lead(_review(), "No chain."))


# --- the helpers --------------------------------------------------------------


def test_its_helpers_are_the_shared_ones():
    """The overview's "Reuse, not copies": this file reads the text with
    tests/test_planning_six_kinds.py's helpers, never copies of them."""
    import test_planning_six_kinds as shared

    for name in ("_read", "_flatten", "_lead", "_between"):
        assert globals().get(name) is getattr(shared, name), name


# --- "Known defects": found, filed, commented on ----------------------------


def test_known_defects_is_a_subsection_of_the_review_step_after_the_filing():
    review = _review()
    assert '\n### "Known defects"\n' in review
    assert review.index("### Filing tickets to fix findings, and split tickets") < review.index('### "Known defects"')


def test_what_goes_on_it_one_comment_each():
    text = _flatten(_known())
    assert "one open issue" in text
    # Both kinds of entry, without the words "outside their changes": a `late` one is on the pull request's own lines.
    assert "the defects reviews find and file no ticket for:" in text
    assert "a note with `known: true`" in text
    assert "each finding a ticket a review filed doesn't file (**No chain**, above)" in text
    # One comment for each defect, so two sessions at once never overwrite each other.
    comment = _flatten(_between(_known(), "\n- **The comment:**", "\n- **Finding it:**"))
    assert "one comment" in comment
    assert "never an edit of its body" in comment and "two sessions" in comment
    for part in ("in plain words", "the file", '"found by review 2 of #<PR>"'):
        assert part in comment, part
    assert "agents' marker" in comment


def test_it_is_filed_when_there_is_none_with_its_title_and_marker():
    filed = _flatten(_between(_known(), "\n- **Filing it:**", "\n- **Two of them:**"))
    assert "when there is none" in filed
    assert 'titled "Known defects"' in filed
    assert f"ends with the line `{MARKER}`, then the agents' marker" in filed
    # Never a ticket: nothing builds it.
    assert "never `ready-for-agent`" in filed


def test_with_two_the_lower_number_stands_and_the_other_is_closed_once_copied():
    two = _flatten(_between(_known(), "\n- **Two of them:**", "\n- **What never goes on it:**"))
    assert "the one with the lower number stands" in two
    assert "comment on that one" in two
    assert "once its comments are copied across" in two
    assert re.search(r"close (each|the) other", two, re.I)
    assert "naming the one that stands" in two
    # A copy says where it came from and when it was first posted, in the same words each time.
    assert '"Copied from #<n>, posted <time>."' in two


def test_a_security_fix_in_known_defects():
    """A security fix in "Known defects"."""
    two = _flatten(_between(_known(), "\n- **Two of them:**", "\n- **What never goes on it:**"))
    assert "only the comments on it posted by an account with write access and carrying the agents' marker" in two
    assert "the rest stay on the closed issue" in two


def test_what_never_goes_on_it():
    never = _flatten(_between(_known(), "\n- **What never goes on it:**", "\n- **The findings table:**"))
    assert "sensitive data" in never and "`profile.md`" in never
    assert "a security or safety finding's details" in never
    assert "`security: main`" in never and "`security: change`" in never


def test_the_findings_table_names_it():
    table = _flatten(_between(_known(), "\n- **The findings table:**", "\n### "))
    assert '"Known defects (#<n>)"' in table


# --- no chain -----------------------------------------------------------------


def test_a_review_filed_ticket_files_only_security_safety_reuse_and_splits():
    text = _no_chain()
    assert "`old` or `late`" in text
    assert "`<!-- workflow:fix-ticket from=<n> kind=old|late -->`" in text
    assert "only those whose `floor` is `security`, `safety` or `reuse`" in text
    assert "its split tickets" in text
    # The others go on "Known defects", by their floors.
    assert re.search(r"`data`, `test` (and|or) `late`", text)
    assert '"Known defects"' in text


def test_no_chain_sends_only_a_security_main_ticket_the_owners_way():
    """A `security` ticket with `security: change` (#923) is never filed but
    fixed in this pull request, as the security line below No chain says; only
    one with `security: main` goes the owner's way."""
    text = _no_chain()
    assert "the first two the owner's way" not in text
    assert "one with `security: main` the owner's way" in text
    assert "one with `security: change` never filed but fixed in this pull request" in text


def test_an_ordinary_or_split_ticket_still_files_old_late_and_split_tickets():
    text = _no_chain()
    assert "An ordinary ticket" in text
    assert "`kind=split`" in text
    assert "files `old`, `late` and `split` tickets as above" in text
    # The three kinds and the machine line are unchanged (tests/test_fix_tickets.py pins them word for word).
    filing = _flatten(_between(_review(), "### Filing tickets to fix findings, and split tickets", "\n### "))
    assert "<!-- workflow:fix-ticket from=<n> kind=old|late|split -->" in filing


def test_no_chain_sits_in_the_filing_before_this_tickets_own_fix_tickets():
    review = _review()
    filing = _between(review, "### Filing tickets to fix findings, and split tickets", "\n### ")
    assert filing.index("**No chain.**") < filing.index("**This ticket's own fix tickets**")


def test_the_marks_line_points_to_known_defects():
    # §3's line on findings: a note below the floor goes on "Known defects".
    line = _flatten(_between(_review(), "Follow the `review-panel` skill", "### The rule for build reviewers"))
    assert '"Known defects"' in line


# --- the conductor, the charter, the run report, the flow --------------------


def test_the_conductor_says_fewer_are_filed_and_where_the_rest_go():
    join = _flatten(_lead(_read(CONDUCTOR), "Tickets filed during the run join it"))
    assert '"Known defects"' in join
    assert "above the floor" in join
    assert "`old` or `late`" in join


def test_the_charter_says_fewer_are_filed_and_where_the_rest_go():
    charter = _read(CHARTER)
    settle = _flatten(_between(charter, "\n- **How a ticket's review settles under the rule for build reviewers**", "\n- **"))
    assert "above the floor" in settle and '"Known defects"' in settle
    join = _flatten(_between(charter, "\n- **Tickets filed during the run join it**", "\n- **"))
    assert '"Known defects"' in join and "`old` or `late`" in join


def test_the_run_report_names_known_defects_where_tickets_join():
    # Where it describes the tickets that joined, it says fewer are filed and where the rest are listed.
    text = _flatten(_read(REPORT))
    joined = _between(text, "Then each ticket that joined the run as it was filed", "Then each ticket carried on")
    assert '"Known defects"' in joined
    assert "fewer since the floor" in joined


def test_the_flow_says_what_a_reviews_findings_become():
    step = _flatten(_between(_read(FLOW), "**What blocks.**", "\n   - **The fixer.**"))
    assert "above the floor" in step
    assert '"Known defects"' in step
    assert "`old` or `late`" in step


# --- the glossary -------------------------------------------------------------


def _glossary_entry() -> str:
    text = _read("docs/glossary.md")
    return _flatten(_between(text, "\n### Known defects\n", "\n### "))


def test_the_glossary_says_what_known_defects_is_and_what_the_floor_is_in_one_sentence():
    what, why = _glossary_entry().split("**Why it matters to you:**")
    assert "a comment each" in what
    # The floor, in one sentence, so "the floor" needs no entry of its own.
    s = [x for x in re.split(r"(?<=[.])\s+", what.strip()) if "floor" in x]
    assert len(s) == 1, s
    for kind in ("a security or safety problem", "lost or exposed data", "a broken test"):
        assert kind in s[0], kind
    assert "### The floor" not in _read("docs/glossary.md")


# --- the changelog ------------------------------------------------------------


def test_the_shared_entry_finds_a_note_by_its_heading():
    """`changelog_notes.entry` starts at the note headed `(<ticket>).`, never at an
    earlier note naming the ticket in its body, as #900's names #901."""
    notes = "**One** (#1). It comes before (#2). More.\n\n**Two** (#2). Its own.\n\n**Three** (#3).\n"
    assert entry("#2", notes) == "**Two** (#2). Its own."
    assert entry("#901").startswith("**`build-ticket` lists the defects below the floor")


def test_the_changelog_notes_it_under_unreleased():
    note = _flatten(entry("#901"))
    assert '"Known defects"' in note
    for words in ("`<!-- workflow:known-defects -->`", "lower number", "`old` or `late`",
                  "`security`, `safety` or `reuse`", "tests/test_known_defects.py", "`VERSION` is unchanged"):
        assert words in note, words
    # No chain's security tickets: only one with `security: main` goes the owner's way.
    assert "the first two the owner's way" not in note
    assert "one with `security: main` the owner's way" in note
    assert "one with `security: change` never filed but fixed in the pull request" in note
