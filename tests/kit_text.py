"""Read the kit's skills and docs as text, for the tests that check what they say.

The planning text tests (`tests/test_planning_six_kinds.py`,
`tests/test_planning_rounds.py`) read a part by its heading or bold lead, so a
rewording that keeps the rule passes. The kit's path is `tests/conftest.py`'s
`KIT` (#913).
"""

import re

from changelog_notes import entry, since_0110
from conftest import KIT

PANEL = "skills/review-panel/SKILL.md"
START = "skills/start/SKILL.md"
FLOW = "docs/flow.md"
CHECKER = "agents/planning-checker.md"


def _read(rel: str) -> str:
    return (KIT / rel).read_text(encoding="utf-8")


def _hooks_lines() -> dict[str, str]:
    """The lines that say which hooks `vendor update` replaces and keeps and
    what verify takes for the guard, each from the kit's own file through
    `_read`, asserting each is there once: `docs/install.md`'s "- The hooks:"
    line, #1056's changelog note's opening paragraph, and the architecture
    page's `vendor.verify` and `vendor._is_kit_hook` lines (#1086)."""
    install = _read("docs/install.md").splitlines()
    page = _read("docs/architecture/scripts--workflow.md").splitlines()
    found = {
        "install.md": [l for l in install if l.startswith("- The hooks:")],
        "#1056's note": entry("#1056", since_0110(_read("CHANGELOG.md"))).split("\n\n")[:1],
        "vendor.verify": [l for l in page if l.startswith("- `vendor.verify`:")],
        "vendor._is_kit_hook": [l for l in page if l.startswith("- `vendor._is_kit_hook`:")],
    }
    for where, lines in found.items():
        assert len(lines) == 1, f"{where}: {len(lines)} lines, not one"
    return {where: line for where, (line,) in found.items()}


def _flatten(text: str) -> str:
    return " ".join(text.split())


def _between(text: str, start: str, end: str) -> str:
    assert start in text, f"has {start!r}"
    return text.split(start, 1)[1].split(end, 1)[0]


def _planning() -> str:
    """`review-panel` §8, up to the next heading, as written."""
    return _between(_read(PANEL), ". The planning review\n", "\n## ")


def _planning_para(lead: str) -> str:
    """`review-panel` §8's part after the bold `lead`, as `_lead` reads it,
    flattened (#964; shared by #998)."""
    return _flatten(_lead(_planning(), lead))


def _checker_section_text(heading: str) -> str:
    """`planning-checker`'s `## <heading>` section, up to the next heading, as
    written, asserting the heading is there (#1028)."""
    return _between(_read(CHECKER), f"\n## {heading}\n", "\n## ")


def _checker_section(heading: str) -> str:
    """`planning-checker`'s `## <heading>` section, up to the next heading,
    flattened, asserting the heading is there (#1000)."""
    return _flatten(_checker_section_text(heading))


def _after_each_round() -> str:
    """`review-panel` §3, After each round, up to §4, as written (#931)."""
    return _between(_read(PANEL), "\n## 3. After each round\n", "\n## 4.")


def _review() -> str:
    """`build-ticket` §3, Review it, up to §4, as written (#930)."""
    return _between(_read("skills/build-ticket/SKILL.md"), "\n## 3. Review it\n", "\n## 4.")


def _spec_path() -> str:
    """`start`'s Spec path, steps 2 and 3, flattened (#934)."""
    return _flatten(_between(_read(START), "2. **The spec.**", "\n4. **Commit what the session wrote,**"))


def _spec_step_3_text() -> str:
    """`start`'s Spec path, step 3 (the tickets), as written (#967)."""
    return _between(_read(START), "3. **The tickets.**", "\n4. **Commit what the session wrote,**")


def _spec_step_3() -> str:
    """`start`'s Spec path, step 3 (the tickets), flattened (#1004)."""
    return _flatten(_spec_step_3_text())


def _spec_step_4() -> str:
    """`start`'s Spec path, step 4 (commit what the session wrote), flattened:
    from `4. **Commit what the session wrote,**` up to step 5's number at a
    line's start, asserting the step is there once and step 5 follows it
    (#1022)."""
    lead = "\n4. **Commit what the session wrote,**"
    text = _read(START)
    assert text.count(lead) == 1, "start has one Spec step 4"
    step = text.split(lead, 1)[1]
    assert "\n5. " in step, "start's Spec step 4 is followed by step 5"
    return _flatten(lead + step.split("\n5. ", 1)[0])


CHECK = "**The breakdown check,**"


def _breakdown_drafted() -> str:
    """Step 3 before **The breakdown check,**: the breakdown as drafted, as
    written (#967)."""
    step = _spec_step_3_text()
    assert step.count(CHECK) == 1, f"step 3 has one {CHECK}"
    return step.split(CHECK, 1)[0]


def _breakdown_check() -> str:
    """Step 3 from **The breakdown check,** to the step's end, as written (#967)."""
    return _spec_step_3_text()[len(_breakdown_drafted()):]


def _show_the_breakdown() -> str:
    """Step 3's **Show the breakdown** paragraph and its question, after its
    bold lead, up to the bullet **A finding left open**, as written (#967)."""
    step = _spec_step_3_text()
    assert step.count("**Show the breakdown**") == 1, "one **Show the breakdown**"
    return _between(step, "**Show the breakdown**", "- **A finding left open**")


def _step_3_carrying_on() -> str:
    """Step 3's **A session that carries on** bullet, after its bold lead, up
    to the next bullet, flattened (#1017)."""
    return _bullet(_spec_step_3(), "A session that carries on")


def _map_decision() -> str:
    """`start`'s Map path, step 4 (each decision), flattened (#965)."""
    return _flatten(_between(_read(START), "4. **Each decision,**", "\n5. **The gate**"))


def _edit_the_spec_first() -> str:
    """`start`'s **Edit the spec first** choice, its bullet, flattened (#966)."""
    return _bullet(_flatten(_read(START)), "Edit the spec first")


def _add_to_an_existing_issue() -> str:
    """`start`'s **Add to an existing issue**, up to the next heading, flattened (#1012)."""
    return _flatten(_between(_read(START), "\n**Add to an existing issue:**\n", "\n## "))


def _quick_ticket_step_1() -> str:
    """`start`'s Quick ticket path, step 1 (the draft, its end check, its batch
    and its one re-read, up to **Publish it**'s question), flattened, asserting
    the path has steps 1 and 2 (#969)."""
    quick = _between(_read(START), "\n**Quick ticket** (flow §2", "\n**Find the cause first:**")
    assert "\n1. " in quick and "\n2. " in quick, "the Quick ticket path has steps 1 and 2"
    return _flatten(quick.split("\n1. ", 1)[1].split("\n2. ", 1)[0])


def _sorting() -> str:
    """`start` §5, Sorting new issues, up to §6, flattened (#969)."""
    return _flatten(_between(_read(START), "\n## 5. Sorting new issues\n", "\n## 6."))


def _in_order(text: str, *words: str) -> None:
    """Asserts each of `words` is in `text`, after the one before it, as an
    edit's steps are ordered (#966; shared by #1013 and #967)."""
    at = [text.index(w) for w in words]
    assert at == sorted(at), list(zip(words, at))


def _bullet(text: str, lead: str) -> str:
    """A flattened text's bullet opening with the bold `lead`, up to the next
    bullet, asserting exactly one opens with it (#934)."""
    start = f"- **{lead}"
    assert text.count(start) == 1, f"one bullet opens with **{lead}"
    return text.split(start, 1)[1].split(" - **", 1)[0]


def _checker_lead(heading: str, lead: str) -> str:
    """The part of `planning-checker`'s `## <heading>` section after the bold
    `lead`, as `_lead` reads it in the section as written, flattened: a list
    item ends before the next line at its indent or less, so a list's last
    item ends at its own last line, before the paragraph after the list
    (#1028)."""
    return _flatten(_lead(_checker_section_text(heading), lead))


def _checker_before_a_round() -> str:
    """`planning-checker`'s **Before a round:** read, flattened (#1000; shared
    by #1005)."""
    return _checker_lead("The reads", "Before a round:")


def _checker_last_read() -> str:
    """`planning-checker`'s **The last read:** read, the last bullet of `## The
    reads`, flattened, up to its own last line: never the section's "There is
    no other re-read." after the list (#1028)."""
    return _checker_lead("The reads", "The last read:")


def _held_back_row() -> str:
    """`start`'s one "Carrying on" row for a held-back build ticket, as written (#934)."""
    (row,) = [l for l in _read(START).splitlines() if l.startswith("| A build ticket held back")]
    return row


def _entry(heading: str) -> str:
    """The glossary's entry under `### <heading>`, up to the next entry, as written (#930)."""
    return _between(_read("docs/glossary.md"), f"\n### {heading}\n", "\n### ")


def _lead(text: str, lead: str) -> str:
    """The text after the bold `lead`, from the one paragraph it opens or, when
    it opens none, the one list item.

    A paragraph (`**<lead>` at a line's start) runs with its list up to the next
    bold-led paragraph; when one opens with the lead it is read as before, and
    list items with the same lead are left alone. Only when no paragraph opens
    with it is a list item read (`- **<lead>`, at any indent): it runs with the
    lines indented under it, blank lines among them, up to the next line at its
    indent or less: the next item, a paragraph or a heading (#930). The blank
    lines after an item are left out."""
    start = f"\n**{lead}"
    paragraphs = text.count(start)
    if paragraphs:
        assert paragraphs == 1, f"one paragraph opens with **{lead}"
        return text.split(start, 1)[1].split("\n\n**", 1)[0]
    items = list(re.finditer(rf"^([ \t]*)- \*\*{re.escape(lead)}", text, re.M))
    assert len(items) == 1, f"one paragraph or list item opens with **{lead}"
    item = items[0]
    depth = len(item.group(1))
    first, *rest = text[item.end():].split("\n")
    lines = [first]
    for line in rest:
        if line.strip() and len(line) - len(line.lstrip()) <= depth:
            break
        lines.append(line)
    while len(lines) > 1 and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def _sentences(text: str) -> list[str]:
    """The flattened `text`'s sentences, in order. A sentence ends at a "." or
    ";" before a capital, a bold lead, a quote, a bracket or a backtick (#963;
    shared by #998)."""
    return [s for s in re.split(r"(?<=[.;])\s+(?=[A-Z*\"(`])", _flatten(text)) if s]


def _sentence(text: str, words: str) -> str:
    """The one sentence of the flattened `text` that has `words`, asserting
    exactly one does, as `_sentences` splits them (#963)."""
    found = [s for s in _sentences(text) if words in s]
    assert len(found) == 1, f"one sentence has {words!r}: {found}"
    return found[0]


ID = "round <n>, finding <k>"


def _carrying_on() -> str:
    """§8 **The count across sessions**' one sentence on what a session that
    carries on asks in its batch (#1004)."""
    return _sentence(_planning_para("The count across sessions."), "no posted question round names")


def _start_questions() -> str:
    """`start`'s "Decision questions": from its bold lead to the next heading, as
    written (#963; shared by #964)."""
    return _between(_read(START), "\n**Decision questions**", "\n## ")


def _start_questions_intro() -> str:
    """`start`'s "Decision questions" after its bold lead, up to its first list
    item (`\\n- `), as written (#964)."""
    return _start_questions().split("\n- ", 1)[0]


def _flow_questions() -> str:
    """The flow's "Decision questions", up to the next heading, as written (#963)."""
    return _between(_read(FLOW), "\n## Decision questions\n", "\n## ")


def _flow_bullet(lead: str) -> str:
    """The bullet of the flow's "Decision questions" opening with the bold
    `lead`, flattened, up to the next bullet, asserting exactly one opens with
    it (#1009)."""
    return _bullet(_flatten(_flow_questions()), lead)


def _flow_questions_intro() -> str:
    """The flow's "Decision questions", its first paragraph, up to the first
    blank line, as written, without the blank line before it (#964)."""
    return _flow_questions().lstrip("\n").split("\n\n", 1)[0]


WHY = "**Why it matters to you:**"


def _entry_what(heading: str) -> str:
    """The glossary entry under `### <heading>`, its explanation before its
    "**Why it matters to you:**" line, as written, asserting the line is there
    (#964)."""
    entry = _entry(heading)
    assert WHY in entry, f"{heading}: no {WHY!r} line"
    return entry.split(WHY, 1)[0]


def _flow_step(section: int, n: int) -> str:
    """Step `n` of the flow's numbered section `section` (#992), flattened:
    from after its number up to the next step's number at a line's start, or
    up to the first unindented paragraph after a blank line, so a section's
    last step ends at its own last paragraph, its indented ones kept. It
    asserts the section and the step are there."""
    flow = _read(FLOW)
    assert f"\n## {section}. " in flow, f"flow has no §{section}"
    s = _between(flow, f"\n## {section}. ", "\n## ")
    assert f"\n{n}. " in s, f"flow §{section} has no step {n}"
    step = s.split(f"\n{n}. ", 1)[1]
    return _flatten(re.split(rf"\n{n + 1}\. |\n[ \t]*\n(?=\S)", step, maxsplit=1)[0])
