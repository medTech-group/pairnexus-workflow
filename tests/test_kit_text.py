"""#913: the planning text tests read the kit's skills and docs with one shared
helper module, `tests/kit_text.py`, which takes the kit's path from
`tests/conftest.py`'s `KIT` rather than defining its own (the overview's
"Reuse, not copies"), and which `docs/architecture/tests.md` lists."""

import ast
import re

import kit_text
import pytest
import test_planning_rounds
import test_planning_six_kinds
from changelog_notes import entry, released, released_log, since_0110
from conftest import KIT

HELPERS = ("_read", "_flatten", "_between", "_planning", "_lead")
PAGE = "docs/architecture/tests.md"


def _defined(rel: str) -> set[str]:
    """The names a tests file defines or assigns at its top level."""
    tree = ast.parse((KIT / rel).read_text(encoding="utf-8"))
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _functions(rel: str) -> dict[str, str]:
    """The top-level functions of the tests file `rel`, each name with its
    source (#1028)."""
    source = kit_text._read(rel)
    return {
        node.name: ast.get_source_segment(source, node)
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef)
    }


def _calls_given(rel: str, words: str, funcs: tuple[str, ...] = (), then: str | None = None) -> list[int]:
    """The lines of the tests file `rel` where a call is given a string holding
    `words`, by position or keyword: only calls to `funcs` (a function's name,
    or a method's, as `split`), when given, and with `then`, only where the
    next string the call is given is `then` exactly (#1030), two keywords'
    strings in either order, or where the call is given `then` and is made on
    a part of a call given `words`, as `log.split(words)[1].split(then)`
    (round 1 of #1030). The one call scanner (#1028), for the tests that no
    file reads a part by hand."""

    def strings(call):
        """The strings `call` is given, each with whether it is a keyword's."""
        given = [*((a, False) for a in call.args), *((k.value, True) for k in call.keywords)]
        return [(a.value, kw) for a, kw in given if isinstance(a, ast.Constant) and isinstance(a.value, str)]

    found = []
    for node in ast.walk(ast.parse(kit_text._read(rel))):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        if funcs and name not in funcs:
            continue
        given = strings(node)
        if then is None:
            if any(words in a for a, _ in given):
                found.append(node.lineno)
            continue
        pairs = [(i, j) for i in range(len(given)) for j in range(len(given))
                 if j == i + 1 or (i != j and given[i][1] and given[j][1])]
        part = getattr(node.func, "value", None)
        made_on = part.value if isinstance(part, ast.Subscript) and isinstance(part.value, ast.Call) else None
        if any(words in given[i][0] and given[j][0] == then for i, j in pairs) or (
            made_on is not None
            and any(words in a for a, _ in strings(made_on))
            and any(a == then for a, _ in given)
        ):
            found.append(node.lineno)
    return found


def _reads_unreleased_alone(rel: str) -> list[int]:
    """The lines of the tests file `rel` where a call is given a string naming
    `## Unreleased` and then `"\n## "`: a read of the `## Unreleased` section
    alone, up to the next heading, which a release empties by moving every note
    under its version (#1030)."""
    heading = "## " + "Unreleased"  # split, so this file's own source doesn't hold the read
    return _calls_given(rel, heading, then="\n## ")


# --- the module: one home, the kit's path from conftest ----------------------


def test_the_module_takes_the_kit_s_path_from_conftest():
    assert kit_text.KIT is KIT
    source = (KIT / "tests/kit_text.py").read_text(encoding="utf-8")
    assert "KIT" not in _defined("tests/kit_text.py"), "no KIT of its own"
    assert "__file__" not in source, "no path worked out of its own"
    assert re.search(r"^from conftest import [^\n]*\bKIT\b", source, re.M)


def test_the_module_holds_the_helpers():
    defined = _defined("tests/kit_text.py")
    for name in HELPERS:
        assert name in defined, name
    assert "PANEL" in defined


# --- the planning text tests use it, with no copy -----------------------------


def test_the_six_kinds_test_uses_the_shared_helpers_with_no_copy():
    defined = _defined("tests/test_planning_six_kinds.py")
    for name in HELPERS + ("PANEL",):
        assert name not in defined, f"{name}: a copy in test_planning_six_kinds.py"
        assert getattr(test_planning_six_kinds, name) is getattr(kit_text, name), name


def test_the_rounds_test_uses_the_shared_helpers_with_no_copy():
    defined = _defined("tests/test_planning_rounds.py")
    for name in ("_read", "_flatten", "_between", "_planning", "PANEL"):
        assert name not in defined, f"{name}: a copy in test_planning_rounds.py"
        assert getattr(test_planning_rounds, name) is getattr(kit_text, name), name
    # Its own `_lead(name)` flattens §8's paragraph through the shared one.
    assert test_planning_rounds._lead_in is kit_text._lead
    source = (KIT / "tests/test_planning_rounds.py").read_text(encoding="utf-8")
    assert "from kit_text import" in source
    assert "from test_planning_six_kinds import" not in source


# --- what each helper returns, unchanged by the move --------------------------


def test_read_gives_a_kit_file_s_text():
    assert kit_text._read("VERSION") == (KIT / "VERSION").read_text(encoding="utf-8")


def test_flatten_joins_any_whitespace_into_single_spaces():
    assert kit_text._flatten("  a\n\n b\t c  ") == "a b c"


def test_between_gives_the_text_after_start_up_to_end():
    assert kit_text._between("x [a] y [b] z", "[a]", "[b]") == " y "
    assert kit_text._between("x [a] y", "[a]", "[b]") == " y"


def test_between_asserts_its_start_is_there():
    try:
        kit_text._between("x y", "[a]", "[b]")
    except AssertionError as e:
        assert "[a]" in str(e)
    else:
        raise AssertionError("no start, no text")


def test_planning_is_review_panel_section_8_up_to_the_next_heading():
    panel = (KIT / kit_text.PANEL).read_text(encoding="utf-8")
    assert kit_text.PANEL == "skills/review-panel/SKILL.md"
    section = kit_text._planning()
    assert panel.split(". The planning review\n", 1)[1].startswith(section)
    assert "\n## " not in section
    assert "**What blocks" in section


def test_lead_gives_the_paragraph_up_to_the_next_bold_lead():
    text = "Intro.\n\n**One.** first\n- item\n\n**Two.** second\n"
    assert kit_text._lead(text, "One.") == "** first\n- item"
    assert kit_text._lead(text, "Two.") == "** second\n"


def test_lead_asserts_one_paragraph_opens_with_it():
    for text in ("no lead here", "\n**One.** a\n\n**One.** b"):
        try:
            kit_text._lead(text, "One.")
        except AssertionError as e:
            assert "**One." in str(e)
        else:
            raise AssertionError(f"{text!r}: not exactly one")


# --- the architecture page lists it --------------------------------------------


def test_the_tests_page_covers_the_module_and_lists_its_helpers():
    page = (KIT / PAGE).read_text(encoding="utf-8")
    assert re.search(r"^Covers: tests/kit_text\.py$", page, re.M)
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    for name in HELPERS:
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S", helpers, re.M), name


# --- #930: `_lead` also reads a list item led by a bold word -------------------


def _refused(text: str, lead: str) -> str:
    try:
        kit_text._lead(text, lead)
    except AssertionError as e:
        return str(e)
    raise AssertionError(f"{text!r}: {lead!r} read, not refused")


def test_lead_reads_a_list_item_with_its_indented_lines_up_to_the_next_item():
    text = (
        "Intro.\n\n"
        "- **One:** first\n"
        "  more of it\n"
        "  - a nested item\n"
        "\n"
        "  ```\n"
        "  code\n"
        "  ```\n"
        "\n"
        "  Its last paragraph.\n"
        "- **Two:** second\n"
    )
    assert kit_text._lead(text, "One:") == (
        "** first\n  more of it\n  - a nested item\n\n  ```\n  code\n  ```\n\n  Its last paragraph."
    )
    assert kit_text._lead(text, "Two:") == "** second"


def test_lead_ends_a_list_item_at_the_next_paragraph_or_heading():
    for after in ("\n\nA paragraph.\n", "\nA paragraph.\n", "\n\n### A heading\n", "\n\n**Bold.** paragraph\n"):
        text = f"- **One:** first\n  more{after}"
        assert kit_text._lead(text, "One:") == "** first\n  more", after


def test_lead_reads_an_indented_list_item_up_to_the_next_at_its_depth():
    text = (
        "1. A step:\n"
        "   - **What blocks.** a finding\n"
        "     blocks only with a reproducer\n"
        "   - **The fixer.** a fresh agent\n"
        "2. Another step.\n"
    )
    assert kit_text._lead(text, "What blocks.") == "** a finding\n     blocks only with a reproducer"
    assert kit_text._lead(text, "The fixer.") == "** a fresh agent"


def test_lead_reads_a_paragraph_as_before_beside_list_items():
    text = "**One.** first\n- **Item:** x\n\n**Two.** second\n- **Other:** y\n"
    assert kit_text._lead("\n" + text, "One.") == "** first\n- **Item:** x"
    assert kit_text._lead("\n" + text, "Two.") == "** second\n- **Other:** y\n"


def test_lead_reads_the_one_paragraph_as_before_when_an_item_shares_its_lead():
    """`review-panel` §10 has the paragraph `**Security.**` and the item
    `- **Security:**`: one paragraph opens with the lead, so `_lead` reads it as
    before and leaves the item alone. An item is read only when no paragraph
    opens with the lead."""
    text = "\n**Security.** the paragraph\n\n**Then.** its list\n- **Marks:** x\n- **Security:** the item\n"
    assert kit_text._lead(text, "Security") == ".** the paragraph"
    assert kit_text._lead(text, "Security:") == "** the item"
    assert kit_text._lead(text + "- **Security:** another item\n", "Security") == ".** the paragraph"


def test_lead_refuses_a_missing_lead_or_one_opening_two_items():
    for text in (
        "- **Other:** x\n",
        "- **One:** a\n- **One:** b\n",
        "- **One:** a\n\n  - **One:** b\n",
        "\n**One:** a\n\n**One:** b\n- **One:** c\n",
    ):
        assert "**One:" in _refused(text, "One:"), text


def test_lead_reads_a_lead_as_written_not_as_a_pattern():
    text = "- **Two (2) a.b:** yes\n- **Two (2) aXb:** no\n"
    assert kit_text._lead(text, "Two (2) a.b:") == "** yes"


def test_the_known_defects_test_reads_its_items_with_the_shared_lead():
    """#930: tests/test_known_defects.py reads `build-ticket`'s list items with
    the shared `_lead`, never by cutting between two items' leads itself."""
    import test_known_defects

    defined = _defined("tests/test_known_defects.py")
    for name in HELPERS:
        assert name not in defined, f"{name}: a copy in test_known_defects.py"
    assert test_known_defects._lead is kit_text._lead
    cuts = _calls_given("tests/test_known_defects.py", "- **", funcs=("_between",))
    assert not cuts, f"list items cut by hand on lines {cuts}"


def test_the_tests_page_says_lead_reads_a_list_item_too():
    page = (KIT / PAGE).read_text(encoding="utf-8")
    entry = re.search(r"^- `_lead`: in `kit_text\.py`, (.*)$", page, re.M).group(1)
    assert "list item" in entry and "indented" in entry
    assert "#930" in entry


# --- #930 round 1: `build-ticket` §3 and a glossary entry, read once -----------

# Each shared reader, with the test files that read with it and no copy of it.
READERS = {
    "_review": ("test_known_defects", "test_attended_rule"),
    "_entry": ("test_known_defects", "test_rule_docs"),
}


def test_the_review_step_and_glossary_entry_readers_are_shared_with_no_copy():
    """The overview's "Reuse, not copies": `build-ticket` §3 and a glossary
    entry are each read by one helper in kit_text.py, which the files that
    read them import rather than copy."""
    import importlib

    assert set(READERS) <= _defined("tests/kit_text.py")
    for name, users in READERS.items():
        for user in users:
            assert name not in _defined(f"tests/{user}.py"), f"{name}: a copy in {user}.py"
            assert getattr(importlib.import_module(user), name) is getattr(kit_text, name), f"{user}.{name}"
    assert "_glossary_entry" not in _defined("tests/test_known_defects.py")
    for user in ("test_known_defects", "test_attended_rule", "test_rule_docs"):
        source = (KIT / f"tests/{user}.py").read_text(encoding="utf-8")
        assert "## 3. Review it" not in source, f"{user}.py cuts build-ticket §3 itself"
        assert '"docs/glossary.md", f"\\n### ' not in source, f"{user}.py cuts a glossary entry itself"


def test_review_is_build_ticket_section_3_up_to_section_4():
    build = (KIT / "skills/build-ticket/SKILL.md").read_text(encoding="utf-8")
    section = kit_text._review()
    assert build.split("\n## 3. Review it\n", 1)[1].startswith(section)
    assert "\n## " not in section
    assert '\n### "Known defects"\n' in section


def test_entry_is_one_glossary_entry_up_to_the_next():
    bar = kit_text._entry("Bar")
    assert "**Why it matters to you:**" in bar
    assert "\n### " not in bar
    assert kit_text._entry("Known defects") != bar


def test_the_tests_page_lists_the_review_step_and_glossary_entry_readers():
    page = (KIT / PAGE).read_text(encoding="utf-8")
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    for name in READERS:
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#930", helpers, re.M), name


# --- #931 round 1: `review-panel` §3, read once --------------------------------


def test_the_after_each_round_reader_is_shared_with_no_copy():
    """The overview's "Reuse, not copies": `review-panel` §3 is read by one
    helper in kit_text.py, which tests/test_known_defects.py imports rather
    than cutting the section itself. The older copies elsewhere are left to
    the architecture pass."""
    import test_known_defects

    assert "_after_each_round" in _defined("tests/kit_text.py")
    assert "_after_each_round" not in _defined("tests/test_known_defects.py")
    assert test_known_defects._after_each_round is kit_text._after_each_round
    source = (KIT / "tests/test_known_defects.py").read_text(encoding="utf-8")
    assert "## 3. After each round" not in source, "test_known_defects.py cuts review-panel §3 itself"


def test_after_each_round_is_review_panel_section_3_up_to_section_4():
    panel = (KIT / kit_text.PANEL).read_text(encoding="utf-8")
    section = kit_text._after_each_round()
    assert panel.split("\n## 3. After each round\n", 1)[1].startswith(section)
    assert "\n## " not in section
    assert "**The fixer.**" in section


def test_the_tests_page_lists_the_after_each_round_reader():
    page = (KIT / PAGE).read_text(encoding="utf-8")
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    assert re.search(r"^- `_after_each_round`: in `kit_text\.py`, \S.*#931", helpers, re.M)


# --- #934 round 1: start's Spec path, its bullets and its held-back row, read once ---

SPEC_READERS = ("_spec_path", "_bullet", "_held_back_row")


def test_the_spec_path_readers_are_shared_and_the_old_rule_read_test_has_no_copy():
    """The overview's "Reuse, not copies": `start`'s Spec path, a bullet in it
    and its carrying-on row for a held-back ticket are each read by one helper
    in kit_text.py, which tests/test_old_rule_read.py imports rather than
    copying. The older copies elsewhere are left to the architecture pass."""
    import test_old_rule_read

    assert set(SPEC_READERS) <= _defined("tests/kit_text.py")
    defined = _defined("tests/test_old_rule_read.py")
    for name in SPEC_READERS:
        assert name not in defined, f"{name}: a copy in test_old_rule_read.py"
        assert getattr(test_old_rule_read, name) is getattr(kit_text, name), name
    source = (KIT / "tests/test_old_rule_read.py").read_text(encoding="utf-8")
    assert '"| A build ticket held back"' not in source, "test_old_rule_read.py finds the row itself"


def test_spec_path_is_start_s_spec_steps_2_and_3_flattened():
    path = kit_text._spec_path()
    assert "\n" not in path and "  " not in path
    assert "**A spec under its safety rules**" in path and "**Closing an open finding**" in path
    assert "**Commit what the session wrote,**" not in path


def test_bullet_gives_a_flattened_bullet_up_to_the_next_and_asserts_one():
    text = "Intro. - **One.** first part - **Two.** second"
    assert kit_text._bullet(text, "One.") == "** first part"
    assert kit_text._bullet(text, "Two.") == "** second"
    for bad in ("no bullet", "- **One.** a - **One.** b"):
        try:
            kit_text._bullet(bad, "One.")
        except AssertionError as e:
            assert "**One." in str(e)
        else:
            raise AssertionError(f"{bad!r}: not exactly one")


def test_held_back_row_is_start_s_one_carrying_on_row_for_a_held_back_ticket():
    row = kit_text._held_back_row()
    assert row.startswith("| A build ticket held back")
    assert "\n" not in row
    assert "Settling a held-back ticket" in row


def test_the_tests_page_lists_the_spec_path_readers():
    page = (KIT / PAGE).read_text(encoding="utf-8")
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    for name in SPEC_READERS:
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#934", helpers, re.M), name


# --- #963 round 1: the "Decided for you" test reads with the shared helpers ------


def test_the_decided_for_you_test_reads_its_entry_and_bullets_with_the_shared_helpers():
    """The overview's "Reuse, not copies": tests/test_decided_for_you.py reads
    the glossary's entry with `_entry_what` (#964; `_entry` before it) and the
    "**The three kinds" bullet with `_lead`, rather than cutting either by hand."""
    import test_decided_for_you

    defined = _defined("tests/test_decided_for_you.py")
    for name in ("_entry_what", "_lead"):
        assert name not in defined, f"{name}: a copy in test_decided_for_you.py"
        assert getattr(test_decided_for_you, name) is getattr(kit_text, name), name
    assert "_kinds" not in defined, "test_decided_for_you.py cuts the three kinds' bullet itself"
    source = (KIT / "tests/test_decided_for_you.py").read_text(encoding="utf-8")
    assert "### Decided for you" not in source, "test_decided_for_you.py cuts the glossary's entry itself"


# --- #963 round 1: a sentence and the flow's "Decision questions", read once ---

DECISION_READERS = ("_sentence", "_flow_questions")


def test_the_decision_readers_are_shared_and_the_decided_for_you_test_has_no_copy():
    """The overview's "Reuse, not copies": a sentence and the flow's "Decision
    questions" are each read by one helper in kit_text.py, which tests/test_decided_for_you.py imports rather than
    copying. The older copies elsewhere are left to the architecture pass."""
    import test_decided_for_you

    assert set(DECISION_READERS) <= _defined("tests/kit_text.py")
    defined = _defined("tests/test_decided_for_you.py")
    for name in DECISION_READERS:
        assert name not in defined, f"{name}: a copy in test_decided_for_you.py"
        assert getattr(test_decided_for_you, name) is getattr(kit_text, name), name
    assert "_sentences" not in defined, "test_decided_for_you.py splits sentences itself"


def test_sentence_gives_the_one_flattened_sentence_with_the_words_and_asserts_one():
    text = "One rule.\nIt  holds; Another\nrule holds. (A note.)"
    assert kit_text._sentence(text, "It") == "It holds;"
    assert kit_text._sentence(text, "Another") == "Another rule holds."
    for words in ("absent", "holds"):
        try:
            kit_text._sentence(text, words)
        except AssertionError as e:
            assert repr(words) in str(e)
        else:
            raise AssertionError(f"{words!r}: not exactly one sentence")


def test_flow_questions_is_the_flow_s_decision_questions_up_to_the_next_heading():
    flow = (KIT / "docs/flow.md").read_text(encoding="utf-8")
    section = kit_text._flow_questions()
    assert flow.split("\n## Decision questions\n", 1)[1].startswith(section)
    assert "\n## " not in section
    assert "- **The three kinds.**" in section


def test_the_tests_page_lists_the_decision_readers():
    page = (KIT / PAGE).read_text(encoding="utf-8")
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    for name in DECISION_READERS:
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#963", helpers, re.M), name


# --- #963 round 3: the changelog's Glossary bullet, read with the shared helper ---


def test_the_decided_for_you_test_reads_the_changelog_s_glossary_bullet_with_lead():
    """The overview's "Reuse, not copies": tests/test_decided_for_you.py reads
    its changelog note's "**Glossary:**" bullet with `_lead`, rather than
    picking the line that opens with it by hand."""
    source = (KIT / "tests/test_decided_for_you.py").read_text(encoding="utf-8")
    assert 'startswith("- **' not in source, "test_decided_for_you.py cuts a bold-led bullet itself"
    assert '_lead(entry("#963"), "Glossary:")' in source


# --- #991: the Spec brief, read with the shared helpers -----------------------


def test_the_decided_for_you_test_reads_the_spec_brief_with_lead():
    """The overview's "Reuse, not copies": tests/test_decided_for_you.py reads
    `review-panel` §8's **Spec:** brief with `_lead`, rather than cutting it
    out of `_planning()` by hand."""
    source = (KIT / "tests/test_decided_for_you.py").read_text(encoding="utf-8")
    assert "_lead(_planning(), \"Spec:\")" in source
    assert not re.search(r"_planning\(\)\s*\.\s*split\(", source), "test_decided_for_you.py cuts §8 by hand"


# --- #992: one numbered step of the flow, read once ---------------------------

FLOW_STEP_LINE = "- `_flow_step`: in `kit_text.py`,"


def _flow_with(monkeypatch, text: str) -> None:
    """`kit_text._flow_step` reads `text` as the flow."""
    monkeypatch.setattr(kit_text, "_read", lambda rel: text if rel == kit_text.FLOW else pytest.fail(rel))


def test_flow_step_is_one_numbered_step_of_a_flow_section_flattened():
    step = kit_text._flow_step(1, 5)
    assert step.startswith("**Review it**")
    assert "\n" not in step and "  " not in step
    assert "**Only then**" not in step  # it ends at the next step
    two = kit_text._flow_step(2, 1)
    assert two.startswith("Settle the idea")
    assert "**Post the owner's answers**" in two and "Label the spec `spec` too" in two  # its indented paragraphs
    assert "Follow `to-tickets`" not in two


def test_flow_step_ends_a_section_s_last_step_at_its_own_last_paragraph():
    # #990's round 2: the reader ran past §4's last step into the section's next paragraph.
    flow = kit_text._read(kit_text.FLOW)
    (own,) = [l for l in flow.splitlines() if l.startswith("   **A pull request of research notes**")]
    step = kit_text._flow_step(4, 4)
    assert step.startswith("**The reviews are clean**")
    assert step.endswith(kit_text._flatten(own))
    assert "This section is the merge rule's one source" not in step
    assert "**The never-list.**" not in step


def test_flow_step_fails_with_a_clear_message_when_the_step_isn_t_there():
    with pytest.raises(AssertionError, match=r"^flow §5 has no step 1$"):
        kit_text._flow_step(5, 1)
    with pytest.raises(AssertionError, match=r"^flow has no §9$"):
        kit_text._flow_step(9, 1)


def test_flow_step_reads_the_step_by_its_own_number_at_a_line_s_start(monkeypatch):
    _flow_with(monkeypatch, "# Flow\n\n## 1. One\n\n1. First\n   1. an inner one\n11. Eleventh\n2. Second\n\n## 2. Two\n\n1. Other\n")
    assert kit_text._flow_step(1, 1) == "First 1. an inner one 11. Eleventh"
    assert kit_text._flow_step(1, 11) == "Eleventh 2. Second"
    assert kit_text._flow_step(2, 1) == "Other"  # the flow's last section, with no heading after it


def test_flow_step_ends_at_an_unindented_paragraph_after_a_blank_line_holding_spaces(monkeypatch):
    _flow_with(monkeypatch, "# Flow\n\n## 3. Three\n\n1. First\n\n   Its own paragraph.\n  \nThe section's paragraph.\n")
    assert kit_text._flow_step(3, 1) == "First Its own paragraph."


def test_the_decided_for_you_test_reads_flow_steps_with_the_shared_reader():
    """The overview's "Reuse, not copies": tests/test_decided_for_you.py reads
    the flow's §1 step 5 and §2 step 1 with `_flow_step`, keeping no copy."""
    import test_decided_for_you

    assert "_flow_step" in _defined("tests/kit_text.py")
    assert "_flow_step" not in _defined("tests/test_decided_for_you.py")
    assert test_decided_for_you._flow_step is kit_text._flow_step
    source = kit_text._read("tests/test_decided_for_you.py")
    assert "_flow_step(1, 5)" in source and "_flow_step(2, 1)" in source


def test_the_tests_page_says_where_flow_step_ends_and_what_it_asserts():
    # #990's round 3: the page's line said "up to the next step" and named no assertion.
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    (line,) = [l for l in helpers.splitlines() if l.startswith(FLOW_STEP_LINE)]
    assert "#992" in line
    for words in (
        "the next step's number at a line's start",
        "the first unindented paragraph after a blank line",
        "a section's last step ends at its own last paragraph",
        "flattened",
        "`flow has no §<section>`",
        "`flow §<section> has no step <n>`",
    ):
        assert words in line, words


def test_the_flow_step_tests_read_and_cut_with_the_shared_helpers():
    """The overview's "Reuse, not copies": no other test #992 added, in
    tests/test_kit_text.py or tests/test_decided_for_you.py, reads a file by
    hand (`read_text(`) or cuts a part by hand (`.split(`) (#995)."""
    named = {
        "tests/test_kit_text.py": (
            "test_flow_step_is_one_numbered_step_of_a_flow_section_flattened",
            "test_flow_step_ends_a_section_s_last_step_at_its_own_last_paragraph",
            "test_flow_step_fails_with_a_clear_message_when_the_step_isn_t_there",
            "test_flow_step_reads_the_step_by_its_own_number_at_a_line_s_start",
            "test_flow_step_ends_at_an_unindented_paragraph_after_a_blank_line_holding_spaces",
            "test_the_decided_for_you_test_reads_flow_steps_with_the_shared_reader",
            "test_the_tests_page_says_where_flow_step_ends_and_what_it_asserts",
        ),
        "tests/test_decided_for_you.py": (
            "test_flow_1_step_5_and_2_step_1_say_the_same",
            "test_changelog_note_for_the_flow_step_reader_under_unreleased",
        ),
    }
    for rel, names in named.items():
        tree = ast.parse(kit_text._read(rel))
        found = {node.name: ast.unparse(node) for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names}
        assert sorted(found) == sorted(names), rel
        for name, source in found.items():
            assert "read_text(" not in source, f"{name} reads a file by hand"
            assert not re.search(r"\.split\(", source), f"{name} cuts a part by hand"


def test_the_decided_for_you_test_takes_no_kit_path_of_its_own():
    """#995: tests/test_decided_for_you.py reads every file with `_read`, so it
    imports no `KIT` and names it nowhere in its code."""
    tree = ast.parse(kit_text._read("tests/test_decided_for_you.py"))
    imported = {alias.asname or alias.name for node in ast.walk(tree) if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names}
    assert "KIT" not in imported
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "KIT"]


def test_changelog_note_for_the_shared_reads_under_unreleased():
    # #995: #992's last two hand reads, found by round 2 of #994, with their note.
    note = entry("#995")
    assert "`_read`" in note and "#994" in note
    assert "tests/test_decided_for_you.py" in note and "tests/test_kit_text.py" in note
    assert "`KIT`" in note
    assert "`VERSION` is unchanged" in note
    assert kit_text._read("VERSION").strip() == released()


# --- #964 round 1: the intros and an entry's explanation, read once -----------

INTRO_READERS = ("_start_questions", "_start_questions_intro", "_flow_questions_intro", "_entry_what")


def test_the_intro_and_entry_readers_are_shared_and_neither_test_cuts_by_hand():
    """The overview's "Reuse, not copies": the intros of `start`'s and the
    flow's "Decision questions" and a glossary entry's explanation are each
    read by one helper in kit_text.py, which tests/test_the_batch.py and
    tests/test_decided_for_you.py import rather than cutting by hand
    (`.split(`)."""
    import test_decided_for_you
    import test_the_batch

    assert set(INTRO_READERS) <= _defined("tests/kit_text.py")
    for module in (test_the_batch, test_decided_for_you):
        rel = f"tests/{module.__name__}.py"
        for name in INTRO_READERS:
            assert name not in _defined(rel), f"{name}: a copy in {rel}"
            assert getattr(module, name) is getattr(kit_text, name), f"{rel}: {name}"
    assert not re.search(r"\.split\(", kit_text._read("tests/test_the_batch.py")), "test_the_batch.py cuts a part by hand"
    tree = ast.parse(kit_text._read("tests/test_decided_for_you.py"))
    names = ("test_the_questions_fixes_sends_are_only_the_three_kinds", "test_the_glossary_says_what_decided_for_you_is")
    found = {node.name: ast.unparse(node) for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names}
    assert sorted(found) == sorted(names)
    for name, source in found.items():
        assert not re.search(r"\.split\(", source), f"{name} cuts a part by hand"


def test_start_questions_intro_is_start_s_decision_questions_up_to_its_first_item():
    intro = kit_text._start_questions_intro()
    assert intro.startswith(" are the ones whose answer is posted as theirs.")
    assert kit_text._start_questions().startswith(intro + "\n- **")
    assert "\n- " not in intro


def test_flow_questions_intro_is_the_flow_s_decision_questions_first_paragraph():
    intro = kit_text._flow_questions_intro()
    assert intro.startswith("The questions whose answer is posted as the owner's")
    assert kit_text._flow_questions().lstrip("\n").startswith(intro + "\n\n")
    assert "\n\n" not in intro and not intro.startswith("\n")


def test_entry_what_is_an_entry_s_explanation_before_its_why_line(monkeypatch):
    what = kit_text._entry_what("Decided for you")
    assert kit_text._entry("Decided for you").startswith(what + "**Why it matters to you:**")
    assert "Why it matters" not in what and "What Claude settled" in what
    # An entry with no why line is refused, never read whole.
    monkeypatch.setattr(kit_text, "_read", lambda rel: "# Glossary\n\n### Shop\n\nWhere you buy.\n\n### Basket\n")
    with pytest.raises(AssertionError, match=r"^Shop: no '\*\*Why it matters to you:\*\*' line$"):
        kit_text._entry_what("Shop")


def test_the_tests_page_lists_the_intro_and_entry_readers():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    for name in INTRO_READERS:
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#964", helpers, re.M), name
    lines = {m[1]: m[0] for m in re.finditer(r"^- `(\w+)`:.*$", helpers, re.M)}
    assert "up to its first list item" in lines["_start_questions_intro"]
    assert "first paragraph" in lines["_flow_questions_intro"]
    assert "before its" in lines["_entry_what"] and "Why it matters to you:" in lines["_entry_what"]


# --- #964 round 2: the glossary's why line, one constant -----------------------


def test_the_why_line_is_one_shared_constant_with_no_copy_in_the_glossary_test():
    """The overview's "Reuse, not copies": the glossary's "**Why it matters to
    you:**" line is `kit_text.py`'s `WHY`, which tests/test_glossary.py imports
    rather than defining its own, and the tests page lists it."""
    import test_glossary

    assert "WHY" in _defined("tests/kit_text.py")
    assert kit_text.WHY == "**Why it matters to you:**"
    assert "WHY" not in _defined("tests/test_glossary.py"), "WHY: a copy in test_glossary.py"
    assert test_glossary.WHY is kit_text.WHY
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    assert re.search(r"^- `WHY`: in `kit_text\.py`, \S.*#964", helpers, re.M)


def test_sentences_gives_every_flattened_sentence_in_order_as_sentence_splits_them():
    # #998: `_sentence` reads its sentence from `_sentences`, so the two never split differently.
    text = "One rule.\nIt  holds; Another\nrule holds. (A note.)"
    assert kit_text._sentences(text) == ["One rule.", "It holds;", "Another rule holds.", "(A note.)"]
    assert kit_text._sentences("") == []
    for s in kit_text._sentences(text):
        assert kit_text._sentence(text, s) == s


def test_planning_para_is_section_8_s_part_after_its_lead_flattened():
    para = kit_text._planning_para("Records:")
    assert para == kit_text._flatten(kit_text._lead(kit_text._planning(), "Records:"))
    assert "\n" not in para and "`--not-clean`" in para


def test_the_batch_tests_read_section_8_and_split_sentences_with_the_shared_readers():
    """The overview's "Reuse, not copies" (#998): neither batch test defines its
    own §8 paragraph reader or splits sentences itself."""
    for name in ("tests/test_the_batch.py", "tests/test_batch_clean_records.py"):
        src = kit_text._read(name)
        assert "def _para" not in src, name
        assert "re.split(" not in src, name
        assert "_planning_para" in src, name


def test_the_tests_page_lists_the_sentences_and_planning_para_readers():
    page = kit_text._read("docs/architecture/tests.md")
    for helper in ("_sentences", "_planning_para"):
        assert f"- `{helper}`: in `kit_text.py`" in page, helper


# --- #999 round 1: the across-sessions test's sentences, read by the shared reader ---


def test_the_across_sessions_test_takes_its_sentences_with_the_shared_reader():
    """The overview's "Reuse, not copies" (#999): tests/test_batch_across_sessions.py
    takes each sentence with `_sentence`, which asserts exactly one has its
    words, never picking one out of `_sentences` itself or cutting a part by
    hand (`.split(`)."""
    src = kit_text._read("tests/test_batch_across_sessions.py")
    assert not re.search(r"\.split\(", src), "test_batch_across_sessions.py cuts a part by hand"
    assert not re.search(r"for \w+ in _sentences\(", src), "test_batch_across_sessions.py picks a sentence by hand"


# --- #1000 round 1: planning-checker's sections, read by one shared reader ---


def test_checker_section_is_one_planning_checker_section_flattened():
    s = kit_text._checker_section("Your inputs")
    raw = kit_text._between(kit_text._read(kit_text.CHECKER), "\n## Your inputs\n", "\n## ")
    assert s == kit_text._flatten(raw)
    assert "\n" not in s and "`/tmp/plan-check-" in s
    assert kit_text.CHECKER == "agents/planning-checker.md"


def test_checker_section_asserts_its_heading_is_there():
    try:
        kit_text._checker_section("No such section")
    except AssertionError:
        return
    raise AssertionError("a missing section read, not refused")


def test_the_current_draft_test_reads_the_checker_with_the_shared_reader():
    """The overview's "Reuse, not copies" (#1000): the test takes no checker
    path of its own and cuts no checker section by hand."""
    assert "CHECKER" not in _defined("tests/test_batch_current_draft.py")
    src = kit_text._read("tests/test_batch_current_draft.py")
    assert "_read(CHECKER)" not in src and "_between(" not in src
    assert "_checker_section" in src


def test_the_tests_page_lists_the_checker_section_reader():
    page = kit_text._read("docs/architecture/tests.md")
    assert re.search(r"^- `_checker_section`: in `kit_text\.py`, \S.*#1000", page, re.M)


# --- #1004 round 1: start's step 3, the carrying-on sentence and the id, read once ---

# Each shared reader, with the test files that read with it and no copy of it.
BATCH_READERS = {
    "_spec_step_3": ("test_open_findings", "test_batch_dropped_finding"),
    "_carrying_on": ("test_batch_across_sessions", "test_batch_dropped_finding"),
    "ID": ("test_batch_across_sessions", "test_batch_dropped_finding"),
}


def test_the_step_3_carrying_on_and_id_readers_are_shared_with_no_copy():
    """The overview's "Reuse, not copies" (#1004): `start`'s Spec step 3, §8's
    carrying-on sentence and a waiting finding's id are each one name in
    kit_text.py, which the files that read them import rather than copy."""
    import importlib

    assert set(BATCH_READERS) <= _defined("tests/kit_text.py")
    for name, users in BATCH_READERS.items():
        for user in users:
            assert name not in _defined(f"tests/{user}.py"), f"{name}: a copy in {user}.py"
            assert getattr(importlib.import_module(user), name) is getattr(kit_text, name), f"{user}.{name}"
    src = kit_text._read("tests/test_batch_dropped_finding.py")
    assert "3. **The tickets.**" not in src, "test_batch_dropped_finding.py cuts step 3 itself"


def test_spec_step_3_is_start_s_spec_step_3_flattened():
    s = kit_text._spec_step_3()
    assert s.startswith("Read `to-tickets`' `SKILL.md`"), s[:40]
    assert "- **A finding the planning review left open" in s
    assert "\n" not in s and "**Commit what the session wrote,**" not in s
    assert s.strip() in kit_text._spec_path()


def test_carrying_on_is_the_count_s_one_sentence_on_what_a_session_that_carries_on_asks():
    s = kit_text._carrying_on()
    assert s == kit_text._sentence(kit_text._planning_para("The count across sessions."), "no posted question round names")
    assert kit_text.ID == "round <n>, finding <k>"


def test_the_tests_page_lists_the_step_3_carrying_on_and_id_readers():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    for name in BATCH_READERS:
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#1004", helpers, re.M), name


# --- #1005 round 1: planning-checker's Before a round read, read once ---

BEFORE_A_ROUND_USERS = ("test_stale_batch_mark", "test_batch_current_draft", "test_batch_dropped_finding")


def test_the_before_a_round_reader_is_shared_with_no_copy():
    """The overview's "Reuse, not copies" (#1005): `planning-checker`'s
    **Before a round:** read is one name in kit_text.py, which the files that
    read it import rather than copy or cut inline."""
    import importlib

    assert "_checker_before_a_round" in _defined("tests/kit_text.py")
    for user in BEFORE_A_ROUND_USERS:
        defined = _defined(f"tests/{user}.py")
        assert "_checker_before_a_round" not in defined, f"a copy in {user}.py"
        assert "_before_a_round" not in defined, f"a copy in {user}.py"
        module = importlib.import_module(user)
        assert module._checker_before_a_round is kit_text._checker_before_a_round, user
        src = kit_text._read(f"tests/{user}.py")
        assert '"Before a round:")' not in src, f"{user}.py cuts the read itself"


def test_checker_before_a_round_is_the_checker_s_before_a_round_bullet_flattened():
    s = kit_text._checker_before_a_round()
    assert s == kit_text._bullet(kit_text._checker_section("The reads"), "Before a round:")
    assert "\n" not in s and "The end check:" not in s
    assert "is a wrong fact" in s, s


def test_the_tests_page_lists_the_before_a_round_reader():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    assert re.search(r"^- `_checker_before_a_round`: in `kit_text\.py`, \S.*#1005", helpers, re.M)


# --- #1009 round 1: the flow's "Decision questions" bullets, read once ---


def test_the_last_rounds_test_reads_the_flow_s_bullets_with_the_shared_reader():
    """The overview's "Reuse, not copies" (#1009): a bullet of the flow's
    "Decision questions" is read by one name in kit_text.py, which
    tests/test_pull_request_last_rounds.py imports rather than copies."""
    import test_pull_request_last_rounds as user

    assert "_flow_bullet" in _defined("tests/kit_text.py")
    assert "_flow_bullet" not in _defined("tests/test_pull_request_last_rounds.py")
    assert user._flow_bullet is kit_text._flow_bullet
    src = kit_text._read("tests/test_pull_request_last_rounds.py")
    assert "_bullet(_flatten(_flow_questions())" not in src, "a copy in test_pull_request_last_rounds.py"


def test_flow_bullet_is_a_bullet_of_the_flow_s_decision_questions_flattened():
    s = kit_text._flow_bullet("Not the planning review.")
    assert s == kit_text._bullet(kit_text._flatten(kit_text._flow_questions()), "Not the planning review.")
    assert "\n" not in s and "The reads that stay" in s, s


def test_the_tests_page_lists_the_flow_bullet_reader():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    assert re.search(r"^- `_flow_bullet`: in `kit_text\.py`, \S.*#1009", helpers, re.M)


# --- #966 round 2: one numbered-step cut in kit_text.py ---


def test_kit_text_cuts_a_numbered_step_in_one_reader():
    """The overview's "Reuse, not copies" (#966 round 2, finding 1): kit_text.py
    cuts a numbered step from after its number in one reader, `_flow_step`,
    rather than in a copy of that cut."""
    source = kit_text._read("tests/kit_text.py")
    tree = ast.parse(source)
    cutters = [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and 'split(f"\\n{n}. "' in ast.get_source_segment(source, node)
    ]
    assert cutters == ["_flow_step"], cutters


# --- #967 round 1: the in-order check, shared ---

IN_ORDER_USERS = ("test_edit_batch", "test_breakdown_first")


def test_the_in_order_check_is_shared_with_no_copy():
    """The overview's "Reuse, not copies" (#967 round 1, finding 1): the check
    that words come in order is one name in kit_text.py, which the files that
    use it import rather than copy. One name, defined once: a second
    definition in kit_text.py is a copy too (#967 correctness pass 3,
    finding 1)."""
    import importlib

    tree = ast.parse(kit_text._read("tests/kit_text.py"))
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_in_order"]
    assert len(defs) == 1, f"kit_text.py defines _in_order {len(defs)} times"
    for user in IN_ORDER_USERS:
        assert "_in_order" not in _defined(f"tests/{user}.py"), f"a copy in {user}.py"
        imports = [
            a
            for n in ast.parse(kit_text._read(f"tests/{user}.py")).body
            if isinstance(n, ast.ImportFrom)
            for a in n.names
            if a.name == "_in_order"
        ]
        assert len(imports) == 1, f"{user}.py imports _in_order {len(imports)} times"
        assert importlib.import_module(user)._in_order is kit_text._in_order, user


def test_in_order_passes_words_in_order_and_fails_them_out_of_order():
    kit_text._in_order("one two three", "one", "three")
    with pytest.raises(AssertionError):
        kit_text._in_order("one two three", "three", "one")


def test_the_tests_page_lists_the_in_order_check():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    lines = re.findall(r"^- `_in_order`: in `kit_text\.py`, \S.*$", helpers, re.M)
    assert len(lines) == 1, lines
    assert "#967" in lines[0], lines[0]


# --- #967 round 1: start's step 3, its breakdown check and Show the breakdown, read once ---

BREAKDOWN_READERS = ("_breakdown_drafted", "_breakdown_check", "_show_the_breakdown")
BREAKDOWN_USERS = ("test_breakdown_check", "test_breakdown_first")


def test_the_breakdown_readers_are_shared_with_no_copy():
    """The overview's "Reuse, not copies" (#967 round 1, findings 2 and 13):
    step 3's drafted breakdown, its breakdown check and its **Show the
    breakdown** are each one name in kit_text.py, which the files that read
    them import rather than copy or cut by hand."""
    import importlib

    assert set(BREAKDOWN_READERS) <= _defined("tests/kit_text.py")
    for user in BREAKDOWN_USERS:
        defined = _defined(f"tests/{user}.py")
        for copy in ("_check", "_showing", "_agreeing", "_before_check"):
            assert copy not in defined, f"{copy}: a copy in {user}.py"
        module = importlib.import_module(user)
        for name in BREAKDOWN_READERS:
            assert getattr(module, name) is getattr(kit_text, name), f"{user}.{name}"
        src = kit_text._read(f"tests/{user}.py")
        assert 'split("**Show the breakdown**"' not in src, f"{user}.py cuts it by hand"
        assert 'split("**The breakdown check' not in src, f"{user}.py cuts it by hand"


def test_the_breakdown_readers_cut_step_3_as_written():
    step = kit_text._spec_step_3_text()
    assert kit_text._spec_step_3() == kit_text._flatten(step)
    drafted, check = kit_text._breakdown_drafted(), kit_text._breakdown_check()
    assert drafted + check == step
    assert "Draft the breakdown" in drafted and "**The breakdown check" not in drafted
    assert check.startswith("**The breakdown check,**") and "**Then publish.**" in check
    shown = kit_text._show_the_breakdown()
    assert shown in check and "\n" in shown
    assert "**Agree these (Recommended)**" in shown and "A finding left open" not in shown


def test_the_tests_page_lists_the_breakdown_readers():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    for name in BREAKDOWN_READERS + ("_spec_step_3_text",):
        assert re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#967", helpers, re.M), name


# --- #1012 round 3: start's **Add to an existing issue**, read once ---


def test_the_closing_test_reads_add_to_an_existing_issue_with_the_shared_reader():
    """The overview's "Reuse, not copies" (#1012 round 3, finding 1): `start`'s
    **Add to an existing issue** is read by one name in kit_text.py, which
    tests/test_closing_open_finding.py imports rather than cutting it inline.
    The older copies elsewhere are left to the architecture pass."""
    import test_closing_open_finding as user

    assert "_add_to_an_existing_issue" in _defined("tests/kit_text.py")
    assert "_add_to_an_existing_issue" not in _defined("tests/test_closing_open_finding.py")
    assert user._add_to_an_existing_issue is kit_text._add_to_an_existing_issue
    src = kit_text._read("tests/test_closing_open_finding.py")
    assert "Add to an existing issue:**" not in src, "test_closing_open_finding.py cuts the path itself"


def test_add_to_an_existing_issue_is_start_s_add_path_up_to_the_next_heading_flattened():
    s = kit_text._add_to_an_existing_issue()
    start = kit_text._read(kit_text.START)
    assert s == kit_text._flatten(kit_text._between(start, "\n**Add to an existing issue:**\n", "\n## "))
    assert s.startswith("1. ") and "\n" not in s and "## " not in s, s[:40]


def test_the_tests_page_lists_the_add_to_an_existing_issue_reader():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    assert re.search(r"^- `_add_to_an_existing_issue`: in `kit_text\.py`, \S.*#1012", helpers, re.M)


# --- #1017 round 1: step 3's **A session that carries on**, read once ---

STEP_3_CARRYING_ON_USERS = ("test_breakdown_old_order", "test_breakdown_first")


def test_the_step_3_carrying_on_reader_is_shared_with_no_copy():
    """The overview's "Reuse, not copies" (#1017 round 1, finding 1): step 3's
    **A session that carries on** bullet is read by one name in kit_text.py,
    which the files that read it import rather than cutting it themselves.
    The older copies elsewhere are left to the architecture pass."""
    import importlib

    assert "_step_3_carrying_on" in _defined("tests/kit_text.py")
    for user in STEP_3_CARRYING_ON_USERS:
        defined = _defined(f"tests/{user}.py")
        assert "_step_3_carrying_on" not in defined, f"a copy in {user}.py"
        assert "_carrying_on" not in defined, f"_carrying_on: a copy in {user}.py"
        assert importlib.import_module(user)._step_3_carrying_on is kit_text._step_3_carrying_on, user
        cuts = _calls_given(f"tests/{user}.py", "A session that carries on")
        assert not cuts, f"{user}.py cuts the bullet itself on lines {cuts}"


def test_step_3_carrying_on_is_step_3_s_carrying_on_bullet_flattened():
    s = kit_text._step_3_carrying_on()
    assert s == kit_text._bullet(kit_text._spec_step_3(), "A session that carries on")
    assert s.startswith("** reads the posts on the spec's issue first."), s[:50]
    assert "\n" not in s and "**Settling a held-back ticket.**" not in s


def test_the_tests_page_lists_the_step_3_carrying_on_reader():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    assert re.search(r"^- `_step_3_carrying_on`: in `kit_text\.py`, \S.*#1017", helpers, re.M)


# --- #1022: start's Spec step 4, read once ---

SPEC_STEP_4_USERS = ("test_planning_round_count", "test_planning_counts", "test_pull_request_asks_once")


def test_the_spec_step_4_reader_is_shared_with_no_copy():
    """The overview's "Reuse, not copies" (#1022, split out of #968's pull
    request #1021, whose round 2 found its reader copying this span): `start`'s
    Spec step 4 is read by one name in kit_text.py, which the files that read
    it import rather than cutting it themselves."""
    import importlib

    assert "_spec_step_4" in _defined("tests/kit_text.py")
    for user in SPEC_STEP_4_USERS:
        assert "_spec_step_4" not in _defined(f"tests/{user}.py"), f"a copy in {user}.py"
        assert importlib.import_module(user)._spec_step_4 is kit_text._spec_step_4, user
        src = kit_text._read(f"tests/{user}.py")
        assert "4. **Commit what the session wrote,**" not in src, f"{user}.py cuts step 4 itself"
    assert "_spec_step(4)" not in kit_text._read("tests/test_planning_counts.py")


def test_spec_step_4_ends_at_step_4_s_last_sentence():
    """Round 1 of #1021, finding 1: step 5 follows step 4 with no blank line
    between them, so a reader cut at a blank line ran on into step 5."""
    step = kit_text._spec_step_4()
    assert step.startswith("4. **Commit what the session wrote,** as flow §2 says."), step[:60]
    assert "\n" not in step and "  " not in step
    # It ends where step 5's number starts, and nothing of step 5 is in it.
    flat = kit_text._flatten(kit_text._read(kit_text.START))
    assert flat.count(step) == 1
    assert flat.split(step, 1)[1].startswith(" 5. **Build in a fresh session.**")
    assert "Build in a fresh session" not in step and " 5. **" not in step, step[-200:]
    # Its last sentence is step 4's last: the spec's "Planning counts".
    last = kit_text._sentences(step)[-1]
    assert last.endswith('("Decision questions", above).') and '"Planning counts"' in last, last


def test_the_spec_step_4_reader_asserts_step_5_follows(monkeypatch):
    """With no step 5 after it, the reader says so rather than running on to
    the end of the file."""
    text = "**Spec**\n3. **The tickets.** x\n4. **Commit what the session wrote,** y.\n\n## Next\n"
    monkeypatch.setattr(kit_text, "_read", lambda rel: text)
    with pytest.raises(AssertionError, match="step 5"):
        kit_text._spec_step_4()


def test_the_tests_page_lists_the_spec_step_4_reader():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    line = re.search(r"^- `_spec_step_4`: in `kit_text\.py`, \S.*#1022\)\.$", helpers, re.M)
    assert line, "the page lists _spec_step_4"
    for words in ("Spec path, step 4", "flattened", "`4. **Commit what the session wrote,**`", "step 5's number"):
        assert words in line[0], words
    for user in SPEC_STEP_4_USERS:
        assert f"`{user}.py`" in line[0], user


def _check_note_1022(log: str) -> None:
    """#1022's note in the changelog text `log`, found through `entry()` alone,
    wherever a release has put it (#1030)."""
    note = entry("#1022", since_0110(log))
    assert "_spec_step_4" in note and "tests/kit_text.py" in note


def test_the_changelog_notes_1022_under_unreleased_with_version_unchanged():
    _check_note_1022(kit_text._read("CHANGELOG.md"))
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelog_notes_1022_still_found_once_a_release_moves_them():
    _check_note_1022(released_log())


# --- #1028: planning-checker's last read and its sections as written, read once ---

CHECKER_READS_USERS = ("test_checker_reads", "test_planning_checker")


def test_checker_section_text_is_one_checker_section_as_written_which_checker_section_flattens():
    raw = kit_text._checker_section_text("Ask or fix")
    assert raw == kit_text._between(kit_text._read(kit_text.CHECKER), "\n## Ask or fix\n", "\n## ")
    assert "\n**The three kinds.**" in raw and "\n## " not in raw
    assert kit_text._checker_section("Ask or fix") == kit_text._flatten(raw)


def test_checker_section_text_asserts_its_heading_is_there():
    with pytest.raises(AssertionError):
        kit_text._checker_section_text("No such section")


def test_checker_lead_reads_a_bullet_in_the_middle_up_to_the_next_bullet():
    end = kit_text._checker_lead("The reads", "The end check:")
    assert end.startswith("** all the answers together"), end[:40]
    assert "\n" not in end and "The breakdown check:" not in end and "- **" not in end, end[-80:]
    # It ends at the bullet's own last sentence, where the next bullet opens.
    assert end.endswith("as well as any finding below."), end[-80:]
    flat = kit_text._checker_section("The reads")
    assert flat.split(end, 1)[1].startswith(" - **The breakdown check:**")


def test_checker_last_read_ends_at_the_last_bullet_s_own_last_sentence():
    """Round 2 of #1026, finding 5: the last bullet has no bullet after it, so
    a cut at the next bullet ran on into "There is no other re-read."."""
    last = kit_text._checker_last_read()
    assert last == kit_text._checker_lead("The reads", "The last read:")
    assert last.startswith("** the one read after a spec's or an edit's last round"), last[:60]
    assert "There is no other re-read" not in last, last[-120:]
    assert "\n" not in last and last.endswith("with its inputs and its rules."), last[-80:]
    # The section's closing paragraph comes after it, and is all that does.
    after = kit_text._checker_section("The reads").split(last, 1)[1]
    assert after == " There is no other re-read.", after


def test_checker_last_read_stops_at_the_list_s_end_on_a_bullet_of_more_lines(monkeypatch):
    text = (
        "## The reads\n\n- **Before a round:** one.\n- **The last read:** two,\n"
        "  still two.\n\n  And two's own paragraph.\n\nAfter the list.\n\n## Next\n"
    )
    monkeypatch.setattr(kit_text, "_read", lambda rel: "\n" + text)
    assert kit_text._checker_last_read() == "** two, still two. And two's own paragraph."
    assert kit_text._checker_lead("The reads", "Before a round:") == "** one."


def test_checker_lead_reads_a_bold_led_paragraph_with_its_list():
    kinds = kit_text._checker_lead("Ask or fix", "The three kinds.**")
    assert kinds.startswith("At the reads that mark them"), kinds[:40]
    assert "1. it would change the owner's own words" in kinds and "mark it the third." in kinds
    assert "In the breakdown check" not in kinds


def test_checker_before_a_round_reads_through_checker_lead():
    assert kit_text._checker_before_a_round() == kit_text._checker_lead("The reads", "Before a round:")


def test_one_call_scanner_in_this_file():
    """The overview's "Reuse, not copies" (#1028, round 2 of #1026, finding 3):
    one scanner finds the calls given a string, for #930's, #1017's and the
    checker-reads tests, none walking a file's calls inline."""
    functions = _functions("tests/test_kit_text.py")
    call = "ast." + "Call"  # split, so this test's own source doesn't hold it
    walkers = [name for name, source in functions.items() if call in source]
    assert walkers == ["_calls_given"], walkers
    for test in (
        "test_the_known_defects_test_reads_its_items_with_the_shared_lead",
        "test_the_step_3_carrying_on_reader_is_shared_with_no_copy",
        "test_the_checker_reads_tests_read_the_last_read_and_ask_or_fix_with_the_shared_readers",
    ):
        assert "_calls_given(" in functions[test], test


def test_functions_gives_a_tests_file_s_top_level_functions_with_their_source(monkeypatch):
    src = (
        "def a():\n"
        "    return f(1)\n"
        "\n\n"
        "class B:\n"
        "    def c(self):\n"
        "        pass\n"
        "\n\n"
        "x = 1\n"
    )
    monkeypatch.setattr(kit_text, "_read", lambda rel: src)
    assert _functions("x.py") == {"a": "def a():\n    return f(1)"}


def test_calls_given_finds_a_call_given_the_words_by_position_or_keyword(monkeypatch):
    src = (
        'a = f(x, "The last read:")\n'
        'b = g(lead="the The last read")\n'
        'c = text.split("The last read")\n'
        'd = h("other")\n'
        'e = ["The last read"]\n'
    )
    monkeypatch.setattr(kit_text, "_read", lambda rel: src)
    assert _calls_given("x.py", "The last read") == [1, 2, 3]
    assert _calls_given("x.py", "The last read", funcs=("split", "g")) == [2, 3]
    assert _calls_given("x.py", "other", funcs=("f",)) == []


def test_the_checker_reads_tests_read_the_last_read_and_ask_or_fix_with_the_shared_readers():
    """The overview's "Reuse, not copies" (#1028, split out of #971's pull
    request #1026): `planning-checker`'s last read, its sections as written
    and their bold-led parts are read by kit_text.py's readers, which both
    files that read the checker import, keeping no reader and no cut of their
    own."""
    import importlib

    assert {"_checker_section_text", "_checker_lead", "_checker_last_read"} <= _defined("tests/kit_text.py")
    for user in CHECKER_READS_USERS:
        rel = f"tests/{user}.py"
        defined = _defined(rel)
        for copy in (
            "_checker_last_read", "_last_read", "_checker_section_text", "_checker_lead", "_checker_section",
            "_raw_section", "_section", "_bullet", "_flatten", "CHECKER",
        ):
            assert copy not in defined, f"{copy}: a copy in {user}.py"
        module = importlib.import_module(user)
        assert module._checker_last_read is kit_text._checker_last_read, user
        assert module._checker_lead is kit_text._checker_lead, user
        # The last read is read only through its reader.
        cuts = _calls_given(rel, "The last read")
        assert not cuts, f"{user}.py reads the last read itself on lines {cuts}"
        # **Ask or fix** is cut by no split, `_between` or `_bullet` of its own.
        for words in ("ask**", "fix**", "On a quick ticket", "In the breakdown check", "The three kinds"):
            cuts = _calls_given(rel, words, funcs=("split", "_between", "_bullet"))
            assert not cuts, f"{user}.py cuts Ask or fix at {words!r} on lines {cuts}"


def test_the_tests_page_lists_the_checker_readers_and_where_the_last_read_stops():
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    lines = {}
    for name in ("_checker_section_text", "_checker_lead", "_checker_last_read"):
        line = re.search(rf"^- `{name}`: in `kit_text\.py`, \S.*#1028\)\.$", helpers, re.M)
        assert line, f"the page lists {name}"
        lines[name] = line[0]
    assert "as written" in lines["_checker_section_text"] and "`_checker_section` flattens" in lines["_checker_section_text"]
    last = lines["_checker_last_read"]
    for words in ("**The last read:**", "its own last line", '"There is no other re-read."', "flattened"):
        assert words in last, words
    for user in CHECKER_READS_USERS:
        assert f"`{user}.py`" in last, user
    lead = lines["_checker_lead"]
    for words in ("as `_lead` reads it", "the next line at its indent or less", "flattened"):
        assert words in lead, words
    # A bold-led paragraph runs past its list, as `_lead` reads it: the page says where it stops.
    paragraph = "a bold-led paragraph with its list and any plain paragraphs after it, up to the next bold-led paragraph or the section's end"
    assert paragraph in lead, lead
    assert "mark it the third." in kit_text._checker_lead("Ask or fix", "The three kinds.**")
    # `_bullet` says where it stops on a list's last bullet, which `_checker_lead` is for.
    bullet = re.search(r"^- `_bullet`: in `kit_text\.py`, .*$", helpers, re.M)[0]
    assert "last bullet" in bullet and "`_checker_lead`" in bullet, bullet


def _check_note_1028(log: str) -> None:
    """#1028's note in the changelog text `log`, found through `entry()` alone,
    wherever a release has put it (#1030)."""
    note = entry("#1028", since_0110(log))
    for name in ("_checker_last_read", "_checker_section_text", "_checker_lead", "tests/kit_text.py", "#1026"):
        assert name in note, name


def test_the_changelog_notes_1028_under_unreleased_with_version_unchanged():
    _check_note_1028(kit_text._read("CHANGELOG.md"))
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelog_notes_1028_still_found_once_a_release_moves_them():
    _check_note_1028(released_log())


# --- #1030: a changelog note test passes after a release too ---


def test_the_released_log_comes_from_the_shared_helper():
    """The overview's "Reuse, not copies" (round 1 of #1030, finding 2): the
    changelog as a release leaves it is `released_log` in `changelog_notes.py`,
    listed on its architecture page, never rewritten here."""
    import changelog_notes

    log = "# Changelog\n\n## " + "Unreleased\n\n**A note** (#1).\n\n## 0.1.9\n"
    moved = changelog_notes.released_log("0.2.0", log)
    assert moved == "# Changelog\n\n## " + "Unreleased\n\n## 0.2.0\n\n**A note** (#1).\n\n## 0.1.9\n"
    assert released(moved) == "0.2.0"
    assert "_released_log" not in _defined("tests/test_kit_text.py")
    cuts = _calls_given("tests/test_kit_text.py", "## " + "Unreleased", funcs=("replace",))
    assert not cuts, f"the changelog rewritten by hand on lines {cuts}"
    helpers = kit_text._between(kit_text._read(PAGE), "\n## Helpers\n", "\n## ")
    assert "- `released_log`: in `changelog_notes.py`" in helpers


def test_a_released_log_has_no_note_left_under_unreleased():
    log = released_log()
    empty = log.index("## Unreleased\n\n## 0.1.99\n")
    for ticket in ("#1022", "#1028"):
        assert log.index(f"({ticket})") > empty, ticket
    assert released(log) == "0.1.99"


def test_reads_unreleased_alone_finds_a_section_read_and_only_that(monkeypatch):
    sources = {
        "bad.py": 'note = _between(_read("CHANGELOG.md"), "## Unreleased\\n", "\\n## ")\n',
        "keyword.py": 'x = cut(log, start="## Unreleased", end="\\n## ")\n',
        "fine.py": (
            'log = text.replace("## Unreleased\\n", "## Unreleased\\n\\n## 0.1.24\\n", 1)\n'
            'start = log.index("## Unreleased\\n")\n'
            'end = log.index("\\n## ", start + 1)\n'
            'notes = _between(log, "## Unreleased\\n", "\\n## 0.1.10\\n")\n'
            'other = _between(log, "\\n## ", "## Unreleased\\n")\n'
        ),
    }
    monkeypatch.setattr(kit_text, "_read", sources.__getitem__)
    assert _reads_unreleased_alone("bad.py") == [1]
    assert _reads_unreleased_alone("keyword.py") == [1]
    assert _reads_unreleased_alone("fine.py") == []


def test_reads_unreleased_alone_finds_a_split_chain_and_keywords_in_any_order(monkeypatch):
    """Round 1 of #1030, finding 1: a section read by a chain of two calls, or
    with its keywords in the other order, is found too."""
    sources = {
        "chain.py": 'notes = log.split("## Unreleased\\n", 1)[1].split("\\n## ", 1)[0]\n',
        "keywords.py": 'x = _between(log, end="\\n## ", start="## Unreleased\\n")\n',
        "fine.py": (
            'notes = log.split("## Unreleased\\n", 1)[1].split("\\n## 0.1.10\\n", 1)[0]\n'
            'version = log.split("\\n## ")[2].split()[0]\n'
            'head = log.split("# Changelog\\n", 1)[1].split("\\n## ", 1)[0]\n'
            'other = _between(log, "\\n## ", "## Unreleased\\n")\n'
            'released = log[log.index("\\n## ", log.index("## Unreleased") + 1) + 4:]\n'
        ),
    }
    monkeypatch.setattr(kit_text, "_read", sources.__getitem__)
    assert _reads_unreleased_alone("chain.py") == [1]
    assert _reads_unreleased_alone("keywords.py") == [1]
    assert _reads_unreleased_alone("fine.py") == []


def test_no_test_reads_the_unreleased_section_alone():
    """A release moves every note out of `## Unreleased` (#1030): a test finds
    its ticket's note through `changelog_notes.entry()`, never in the
    `## Unreleased` section alone, so it passes on the release commit too."""
    files = sorted(p for p in (KIT / "tests").rglob("*.py") if "fixtures" not in p.relative_to(KIT).parts)
    assert KIT / "tests" / "test_kit_text.py" in files
    found = {
        str(p.relative_to(KIT)): lines
        for p in files
        if (lines := _reads_unreleased_alone(str(p.relative_to(KIT))))
    }
    assert not found, f"reads `## Unreleased` alone: {found}"


def _check_note_1030(log: str) -> None:
    note = entry("#1030", since_0110(log))
    for words in ("#1022", "#1028", "`entry()`", "`released()`", "`_calls_given`", "tests/test_kit_text.py"):
        assert words in note, words


def test_the_changelog_note_1030_cites_contributing_only_where_it_says_so():
    """Round 1 of #1030, finding 3: a reader following the note's or the
    helper's citation to learn how a release treats `## Unreleased` finds it."""
    import changelog_notes

    says_so = "Unreleased" in kit_text._read("CONTRIBUTING.md")
    for text in (entry("#1030"), changelog_notes.released_log.__doc__):
        assert says_so or "CONTRIBUTING.md" not in text, text[:80]


def test_the_changelog_note_1030_with_version_unchanged():
    _check_note_1030(kit_text._read("CHANGELOG.md"))
    _check_note_1030(released_log())
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()
