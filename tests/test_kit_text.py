"""#913: the planning text tests read the kit's skills and docs with one shared
helper module, `tests/kit_text.py`, which takes the kit's path from
`tests/conftest.py`'s `KIT` rather than defining its own (the overview's
"Reuse, not copies"), and which `docs/architecture/tests.md` lists."""

import ast
import re

import kit_text
import test_planning_rounds
import test_planning_six_kinds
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
