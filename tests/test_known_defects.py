"""#901: `build-ticket` files a ticket only above the floor, lists the rest on
the project's one "Known defects" issue, and a ticket a review filed starts no
chain (ADR 0003, item 7). Read as a text contract on `build-ticket` §3, the
conductor, the charter page, the run report and the flow, by bold lead and key
phrase as `tests/test_review_floor.py` reads `review-panel` §10: each test
checks what a part says, not its exact wording."""

import re

from changelog_notes import since_0110
from conftest import KIT

BUILD = "skills/build-ticket/SKILL.md"
CONDUCTOR = "skills/conductor/SKILL.md"
REPORT = "skills/run-report/SKILL.md"
CHARTER = "docs/charter.md"
FLOW = "docs/flow.md"
MARKER = "<!-- workflow:known-defects -->"


def _read(rel: str) -> str:
    return (KIT / rel).read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _review() -> str:
    """`build-ticket` §3, up to §4."""
    return _read(BUILD).split("\n## 3. Review it\n", 1)[1].split("\n## 4.", 1)[0]


def _lead(text: str, lead: str) -> str:
    """The paragraph that opens with `**<lead>`, with its list, up to the next
    bold lead or heading; or the list item led by `- **<lead>`, up to the next item."""
    m = re.search(r"(?m)^(- )?\*\*" + re.escape(lead), text)
    assert m, f"a paragraph or item led by **{lead}"
    rest = text[m.start():]
    end = re.search(r"\n(?=- )|\n\n" if m.group(1) else r"\n\n(?=\*\*|#)", rest[2:])
    return rest if end is None else rest[: end.start() + 2]


def _known() -> str:
    """The "Known defects" subsection of §3."""
    return _review().split('\n### "Known defects"\n', 1)[1]


def _no_chain() -> str:
    return _flat(_lead(_review(), "No chain."))


# --- "Known defects": found, filed, commented on ----------------------------


def test_known_defects_is_a_subsection_of_the_review_step_after_the_filing():
    review = _review()
    assert '\n### "Known defects"\n' in review
    assert review.index("### Filing tickets to fix findings, and split tickets") < review.index('### "Known defects"')


def test_what_goes_on_it_one_comment_each():
    text = _flat(_known())
    assert "one open issue" in text
    assert "a note with `known: true`" in text
    # One comment for each defect, so two sessions at once never overwrite each other.
    comment = _flat(_lead(_known(), "The comment:"))
    assert "one comment" in comment
    assert "never an edit of its body" in comment and "two sessions" in comment
    for part in ("in plain words", "the file", '"found by review 2 of #<PR>"'):
        assert part in comment, part
    assert "agents' marker" in comment


def test_it_is_found_by_its_marker_among_the_open_issues_from_an_account_with_write_access():
    found = _flat(_lead(_known(), "Finding it:"))
    assert f"`{MARKER}`" in found
    assert "open issues" in found
    assert "an account with write access" in found
    assert "never by its title" in found
    # The permission it reads, so a person's issue copying the marker never counts.
    assert "collaborators/<login>/permission" in found


def test_it_is_filed_when_there_is_none_with_its_title_and_marker():
    filed = _flat(_lead(_known(), "Filing it:"))
    assert "when there is none" in filed
    assert 'titled "Known defects"' in filed
    assert f"ends with the line `{MARKER}`, then the agents' marker" in filed
    # Never a ticket: nothing builds it.
    assert "never `ready-for-agent`" in filed


def test_with_two_the_lower_number_stands_and_the_other_is_closed_once_copied():
    two = _flat(_lead(_known(), "Two of them:"))
    assert "the one with the lower number stands" in two
    assert "comment on that one" in two
    assert "once its comments are copied across" in two
    assert re.search(r"close (each|the) other", two, re.I)
    assert "naming the one that stands" in two


def test_what_never_goes_on_it():
    never = _flat(_lead(_known(), "What never goes on it:"))
    assert "sensitive data" in never and "`profile.md`" in never
    assert "a security or safety finding's details" in never
    assert "`security: main`" in never and "`security: change`" in never


def test_the_findings_table_names_it():
    table = _flat(_lead(_known(), "The findings table:"))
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
    filing = _flat(_review().split("### Filing tickets to fix findings, and split tickets", 1)[1])
    assert "<!-- workflow:fix-ticket from=<n> kind=old|late|split -->" in filing


def test_no_chain_sits_in_the_filing_before_this_tickets_own_fix_tickets():
    review = _review()
    filing = review.split("### Filing tickets to fix findings, and split tickets", 1)[1]
    assert filing.index("**No chain.**") < filing.index("**This ticket's own fix tickets**")


def test_the_marks_line_points_to_known_defects():
    # §3's line on findings: a note below the floor goes on "Known defects".
    line = _flat(_review().split("### The rule for build reviewers", 1)[0])
    assert '"Known defects"' in line


# --- the conductor, the charter, the run report, the flow --------------------


def test_the_conductor_says_fewer_are_filed_and_where_the_rest_go():
    join = _flat(_lead(_read(CONDUCTOR), "Tickets filed during the run join it"))
    assert '"Known defects"' in join
    assert "above the floor" in join
    assert "`old` or `late`" in join


def test_the_charter_says_fewer_are_filed_and_where_the_rest_go():
    text = _flat(_read(CHARTER))
    settle = text.split("**How a ticket's review settles under the rule for build reviewers**", 1)[1].split("**A charter change", 1)[0]
    assert "above the floor" in settle and '"Known defects"' in settle
    join = text.split("**Tickets filed during the run join it**", 1)[1].split("- **A session that isn't", 1)[0]
    assert '"Known defects"' in join and "`old` or `late`" in join


def test_the_run_report_lists_what_the_run_added_to_known_defects():
    text = _flat(_read(REPORT))
    follow = text.split("**Follow-ups.**", 1)[1].split("8. **", 1)[0]
    assert '"Known defects"' in follow
    assert "added" in follow and "during the run" in follow
    # Where it describes the tickets that joined, it says fewer are filed.
    joined = text.split("Then each ticket that joined the run as it was filed", 1)[1].split("Then each ticket carried on", 1)[0]
    assert '"Known defects"' in joined


def test_the_flow_says_what_a_reviews_findings_become():
    step = _flat(_read(FLOW).split("**What blocks.**", 1)[1].split("\n   - **The fixer.**", 1)[0])
    assert "above the floor" in step
    assert '"Known defects"' in step
    assert "`old` or `late`" in step


# --- the glossary -------------------------------------------------------------


def _glossary_entry() -> str:
    text = _read("docs/glossary.md")
    return _flat(text.split("\n### Known defects\n", 1)[1].split("\n### ", 1)[0])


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


def _note() -> str:
    """This ticket's note: the one whose heading ends with `(#901).` (#900's
    note names #901 in its body, so `entry` would find that one first)."""
    notes = since_0110()
    m = re.search(r"(?m)^\*\*[^\n]*\(#901\)\.", notes)
    assert m, "a note headed for #901"
    return notes[m.start():notes.index("\n\n**", m.start())]


def test_the_changelog_notes_it_under_unreleased():
    note = _flat(_note())
    assert '"Known defects"' in note
    for words in ("`<!-- workflow:known-defects -->`", "lower number", "`old` or `late`",
                  "`security`, `safety` or `reuse`", "tests/test_known_defects.py", "`VERSION` is unchanged"):
        assert words in note, words
