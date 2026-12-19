"""#1063: one walk gives each text in a JSON value with its path
(`issues.strings_at`), and both the guard's `_strings` and the charter's
`page_texts` read texts through it, neither keeping a walk of its own.
Seams: `issues.strings_at`, `guard._strings` and `charter.page_texts`."""

import tracemalloc

from changelog_notes import KIT, entry, released, released_log, since_0110
from kit_text import _sentence
from workflow import charter, guard, issues


def test_each_text_with_its_path():
    value = {
        "approval": "yes",
        "amendments": [{"change": "go on", "by": "owner"}, {"change": "stop", "n": 3}],
        "limits": {"ends_at": "2099-01-01", "hours": 8, "on": True, "none": None},
    }
    assert issues.strings_at(value) == [
        ("approval", "yes"),
        ("amendments[0].change", "go on"),
        ("amendments[0].by", "owner"),
        ("amendments[1].change", "stop"),
        ("limits.ends_at", "2099-01-01"),
    ]


def test_a_text_alone_and_a_list_at_the_top():
    assert issues.strings_at("just this") == [("", "just this")]
    assert issues.strings_at(["a", ["b"], {"c": "d"}]) == [("[0]", "a"), ("[1][0]", "b"), ("[2].c", "d")]


def test_a_path_to_start_from():
    assert issues.strings_at({"line": "x"}, "estimate") == [("estimate.line", "x")]
    assert issues.strings_at(["x"], "warnings") == [("warnings[0]", "x")]


def test_values_that_hold_no_text():
    for value in (None, 3, 2.5, True, {}, [], {"a": [1, {"b": None}]}):
        assert issues.strings_at(value) == []


def test_the_guard_reads_texts_through_it(monkeypatch):
    seen = []

    def spy(value, path=""):
        seen.append(value)
        return [("p", "from the shared walk")]

    monkeypatch.setattr(issues, "strings_at", spy)
    inp = {"body": "hello"}
    assert guard._strings(inp) == ["from the shared walk"]
    assert seen == [inp]


def test_the_guard_keeps_its_texts_in_order():
    inp = {"a": "one", "b": ["two", {"c": "three", "d": 4}], "e": None}
    assert guard._strings(inp) == ["one", "two", "three"]
    assert guard._strings("alone") == ["alone"]
    assert guard._strings(7) == []


def test_page_texts_reads_the_charter_through_it(monkeypatch):
    seen = []

    def spy(value, path=""):
        seen.append(value)
        return [("amendments[0].change", "from the shared walk")]

    monkeypatch.setattr(issues, "strings_at", spy)
    c = charter.defaults(["deploy staging"])
    assert charter.page_texts(c) == [("the charter's `amendments[0].change`", "from the shared walk")]
    assert seen == [c]


def test_neither_keeps_a_walk_of_its_own():
    assert not hasattr(charter, "_strings_at")


def test_guard_round_1():
    """Round 1 of #1063's review: the guard."""
    inp = {"body": "x", "k" * 50_000: [""] * 1_000}
    tracemalloc.start()
    try:
        texts = guard._strings(inp)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert texts == ["x"] + [""] * 1_000
    assert peak < 1_000_000


def test_no_paths_when_the_path_is_none():
    value = {"a": "one", "b": ["two", {"c": "three", "d": 4}]}
    assert issues.strings_at(value, None) == [(None, "one"), (None, "two"), (None, "three")]
    assert issues.strings_at(value) == [("a", "one"), ("b[0]", "two"), ("b[1].c", "three")]


def test_guard_round_1_again(profile, tmp_path):
    """Round 1 of #1063's review: the guard, again."""
    d = "MRN-123456"
    for i in range(3_000):
        d = {"k": d} if i % 2 else [d]
    post = {"tool_name": "mcp__github__add_issue_comment", "tool_input": {"body": "ok <!-- workflow:agent -->", "d": d}}
    ticket = guard.decide(post, profile, "ticket", tmp_path, "b")
    assert (ticket.action, "MRN" in ticket.reason) == ("deny", True)
    assert guard.decide(post, profile, "attended", tmp_path, "b").action == "ask"
    assert guard._strings({"d": d}) == ["MRN-123456"]


def test_guard_round_2(profile, tmp_path):
    """Round 2 of #1063's review: the guard, a clean post."""
    d = "fine"
    for i in range(3_000):
        d = {"k": d} if i % 2 else [d]
    deep = {"tool_name": "mcp__github__add_issue_comment", "tool_input": {"body": "ok <!-- workflow:agent -->", "d": d}}
    shallow = {"tool_name": "mcp__github__add_issue_comment", "tool_input": {"body": "ok <!-- workflow:agent -->", "d": {"k": ["fine"]}}}
    for role in ("ticket", "conductor"):
        assert guard.decide(shallow, profile, role, tmp_path, "b").action == "allow"
        assert guard.decide(deep, profile, role, tmp_path, "b").action == "allow"
    assert guard._strings({"d": d}) == ["fine"]


# --- the changelog (#1073) ----------------------------------------------------


def _check_note_1063(note: str) -> None:
    """What #1073's criteria list, each read in its own sentence, so a word
    elsewhere in the note can't stand in for it."""
    walk = _sentence(note, "`guard._strings`")
    for words in ("`issues.strings_at`", "one walk", "`charter.page_texts`"):
        assert words in walk, walk
    _sentence(note, "`charter._strings_at` is gone")
    before = _sentence(note, "990 levels")
    assert "used to make the guard fail" in before, before
    assert "refused in ticket and conductor sessions" in before, before
    assert "can't-decide fallback in attended ones" in before, before
    now = _sentence(note, "Now it is checked like any other input")
    assert "refused or asked about when it holds sensitive text" in now, now
    assert "allowed when clean" in now, now
    deep = _sentence(note, "too deep for Python's JSON reader")
    assert "as before" in deep, deep
    assert "refused in ticket and conductor sessions" in deep, deep
    assert "can't-decide fallback in attended ones" in deep, deep
    assert "refused as before" not in note
    splice = _sentence(note, "`charter splice` is unchanged")
    assert "`validate` refuses" in splice, splice
    updating = note[note.index("For projects updating"):]
    assert "`VERSION` is unchanged" in updating, updating
    assert "`tests/test_strings_at.py`" in updating, updating


def test_the_changelog_note_1063_says_what_the_guard_now_decides():
    _check_note_1063(entry("#1063"))
    _check_note_1063(entry("#1063", since_0110(released_log())))
    assert (KIT / "VERSION").read_text(encoding="utf-8").strip() == released()


def test_the_changelog_note_1063_check_refuses_a_second_matching_sentence():
    """The check reads each point from the one sentence that says it: a second
    sentence with the same words fails it, wherever it stands."""
    note = entry("#1063")
    twice = note.replace(
        " Now it is checked",
        " A tool input nested deeper than about 990 levels used to make the guard fail. Now it is checked",
        1,
    )
    assert twice != note
    try:
        _check_note_1063(twice)
    except AssertionError as e:
        assert "one sentence has '990 levels'" in str(e), e
        return
    raise AssertionError("a second sentence on the 990 levels went unnoticed")
