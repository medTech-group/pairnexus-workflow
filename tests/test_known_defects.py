"""#901: `build-ticket` files a ticket only above the floor, lists the rest on
the project's one "Known defects" issue, and a ticket a review filed starts no
chain (ADR 0003, item 7). Read as a text contract on `build-ticket` §3, the
conductor, the charter page, the run report and the flow, by bold lead and key
phrase as `tests/test_review_floor.py` reads `review-panel` §10: each test
checks what a part says, not its exact wording."""

import json
import re
import shutil
import subprocess

import pytest

from changelog_notes import entry
from conftest import git
from test_planning_six_kinds import _between, _flatten, _lead, _read
from workflow.guard import decide
from workflow.profile import load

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


def test_the_shared_lead_reads_a_paragraph_or_a_list_item():
    text = (
        "Intro.\n\n**Para.** one\n- a list\n\n**Next.** two:\n"
        "- **Item:** three\n  more\n\n  ```\n  code\n  ```\n\n  after\n- **Other:** four\n\nEnd.\n"
    )
    # A paragraph, with its list, up to the next bold-led paragraph: as before.
    assert _lead(text, "Para.") == "** one\n- a list"
    # A list item, with its indented lines, up to the next item or paragraph.
    assert _lead(text, "Item:") == "** three\n  more\n\n  ```\n  code\n  ```\n\n  after"
    assert _lead(text, "Other:") == "** four"
    # A lead that opens nothing, or two items, is still refused.
    for lead, bad in (("Missing:", text), ("Other:", text + "- **Other:** again\n")):
        try:
            _lead(bad, lead)
        except AssertionError:
            continue
        raise AssertionError(f"{lead} read from {bad!r}")


# --- "Known defects": found, filed, commented on ----------------------------


def test_known_defects_is_a_subsection_of_the_review_step_after_the_filing():
    review = _review()
    assert '\n### "Known defects"\n' in review
    assert review.index("### Filing tickets to fix findings, and split tickets") < review.index('### "Known defects"')


def test_what_goes_on_it_one_comment_each():
    text = _flatten(_known())
    assert "one open issue" in text
    assert "a note with `known: true`" in text
    # One comment for each defect, so two sessions at once never overwrite each other.
    comment = _flatten(_lead(_known(), "The comment:"))
    assert "one comment" in comment
    assert "never an edit of its body" in comment and "two sessions" in comment
    for part in ("in plain words", "the file", '"found by review 2 of #<PR>"'):
        assert part in comment, part
    assert "agents' marker" in comment


def test_it_is_found_by_its_marker_among_the_open_issues_from_an_account_with_write_access():
    found = _flatten(_lead(_known(), "Finding it:"))
    assert f"`{MARKER}`" in found
    assert "open issues" in found
    assert "an account with write access" in found
    assert "never by its title" in found
    # The permission it reads, so a person's issue copying the marker never counts.
    assert "collaborators/<login>/permission" in found


def _finding_listing() -> str:
    """The command in **Finding it:** that lists the open issues holding the line."""
    return _lead(_known(), "Finding it:").split("```\n", 2)[1].strip()


def test_finding_it_has_its_own_listing_of_the_open_issues():
    # Not "This ticket's own fix tickets"'s listing: that one prints only a fix-ticket line.
    assert _finding_listing().startswith("gh api 'repos/<repo>/issues?state=open&per_page=100' --paginate --jq '")
    assert "workflow:fix-ticket" not in _finding_listing()


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq isn't installed")
def test_the_finding_listing_prints_each_issue_holding_the_line(tmp_path):
    jq = _finding_listing().split("--jq '", 1)[1].rsplit("'", 1)[0]
    issues = [
        {"number": 50, "title": "Known defects", "user": {"login": "owner"},
         "body": f"Lesser defects.\n{MARKER}\n<!-- workflow:agent -->"},
        {"number": 51, "title": "Known defects", "user": {"login": "owner"}, "body": "No line here."},
        {"number": 52, "title": "Renamed", "user": {"login": "owner"}, "body": f"Edited on the web.\r\n{MARKER}\r\n"},
        {"number": 53, "title": "Someone's copy", "user": {"login": "someone"}, "body": MARKER},
        # A ticket quoting the line inside its text isn't it.
        {"number": 54, "title": "A ticket about it", "user": {"login": "owner"},
         "body": f"Its body ends with `{MARKER}`.\n<!-- workflow:agent -->"},
        {"number": 55, "title": "a pull request", "pull_request": {}, "user": {"login": "owner"}, "body": MARKER},
        {"number": 56, "title": "No body", "user": {"login": "owner"}, "body": None},
    ]
    (tmp_path / "page.json").write_text(json.dumps(issues))
    out = subprocess.run(["jq", "-r", jq, str(tmp_path / "page.json")], capture_output=True, text=True, check=True).stdout
    # The author is listed, for the write-access check that follows.
    assert out.splitlines() == ["#50 owner", "#52 owner", "#53 someone"]


def test_the_guard_lets_the_finding_listing_through_in_a_ticket_session(repo):
    branch = "claude/build-87"
    git(repo, "checkout", "-qb", branch)
    cmd = _finding_listing().replace("<repo>", "acme/demo")
    d = decide({"tool_name": "Bash", "tool_input": {"command": cmd}}, load(repo), "ticket", repo, branch)
    assert d.action == "allow", d.reason


def test_it_is_filed_when_there_is_none_with_its_title_and_marker():
    filed = _flatten(_lead(_known(), "Filing it:"))
    assert "when there is none" in filed
    assert 'titled "Known defects"' in filed
    assert f"ends with the line `{MARKER}`, then the agents' marker" in filed
    # Never a ticket: nothing builds it.
    assert "never `ready-for-agent`" in filed


def test_the_issue_and_a_no_chain_comment_say_which_kind_of_defect_it_is():
    # Not every entry is outside a change: a `late` one is on the pull request's own lines.
    assert "the defects reviews find and file no ticket for:" in _flatten(_known())
    # The body names both kinds: lesser defects, and graver ones a review-filed ticket's pull request doesn't file.
    filed = _flatten(_lead(_known(), "Filing it:"))
    assert "lesser defects reviews found outside their changes" in filed
    assert "graver ones a pull request building a ticket a review filed doesn't file" in filed
    # A comment No chain moved there says its floor in plain words.
    comment = _flatten(_lead(_known(), "The comment:"))
    assert "**No chain**" in comment
    for floor, words in (
        ("data", "lost or exposed data"),
        ("test", "a broken or flaky test or a failing required check"),
        ("late", "on lines already reviewed in the pull request that found it"),
    ):
        assert f'"{words}" (`{floor}`)' in comment, floor


def test_with_two_the_lower_number_stands_and_the_other_is_closed_once_copied():
    two = _flatten(_lead(_known(), "Two of them:"))
    assert "the one with the lower number stands" in two
    assert "comment on that one" in two
    assert "once its comments are copied across" in two
    assert re.search(r"close (each|the) other", two, re.I)
    assert "naming the one that stands" in two


def test_a_security_fix_in_known_defects():
    """A security fix in "Known defects"."""
    two = _flatten(_lead(_known(), "Two of them:"))
    assert "only the comments on it posted by an account with write access and carrying the agents' marker" in two
    assert "the rest stay on the closed issue" in two


def test_what_never_goes_on_it():
    never = _flatten(_lead(_known(), "What never goes on it:"))
    assert "sensitive data" in never and "`profile.md`" in never
    assert "a security or safety finding's details" in never
    assert "`security: main`" in never and "`security: change`" in never


def test_the_findings_table_names_it():
    table = _flatten(_lead(_known(), "The findings table:"))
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
    settle = _flatten(_lead(charter, "How a ticket's review settles under the rule for build reviewers**"))
    assert "above the floor" in settle and '"Known defects"' in settle
    join = _flatten(_lead(charter, "Tickets filed during the run join it**"))
    assert '"Known defects"' in join and "`old` or `late`" in join


def test_the_run_report_lists_what_the_run_added_to_known_defects():
    text = _flatten(_read(REPORT))
    follow = _between(text, "**Follow-ups.**", "8. **")
    assert '"Known defects"' in follow
    assert "added" in follow and "during the run" in follow
    # Where it describes the tickets that joined, it says fewer are filed.
    joined = _between(text, "Then each ticket that joined the run as it was filed", "Then each ticket carried on")
    assert '"Known defects"' in joined


def test_a_security_fix_in_the_run_report():
    """A security fix in the run report."""
    follow = _flatten(_between(_read(REPORT), "**Follow-ups.**", "8. **"))
    known = follow.split('"Known defects"', 1)[1]
    assert "by an account with write access" in known
    assert "carrying the agents' marker" in known


def test_the_run_report_finds_known_defects_as_build_ticket_does_and_counts_a_copy_by_its_first_time():
    gather = _flatten(_between(_read(REPORT), "## Gather the record", "## Its sections"))
    known = _between(gather, '**"Known defects":**', "- **")
    assert "**Finding it**" in known and "the lower number" in known
    # A copy says where it came from and when it was first posted, in the same words each time.
    copied = '"Copied from #<n>, posted <time>."'
    assert copied in _flatten(_lead(_known(), "Two of them:"))
    follow = _flatten(_between(_read(REPORT), "**Follow-ups.**", "8. **"))
    assert copied in follow
    # A defect found before the run and copied across during it isn't what the run added.
    assert "by the time it gives" in follow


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
