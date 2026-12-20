"""#1139 (found by round 3 of #423's review): how the rule for GitHub's own
ref writes reads whether the shell may change a field (`ref`, `sha`, `head`,
`base`, `new_name`) in `_ref_value`. Each field the guard's `_shell_spelled`
reads as one the shell may change, `_ref_value` reads alike; a brace list or a
tilde at the start or after `:` makes the call unsure, asked in a planning
session and refused in the conductor, and a tilde after a later `=` is read as
written. Since #1156 it reads the field through `_shell_spelled`'s `value`
mode, with `_brace_list` beside it.

The calls are data given to `workflow hook guard`; only the set-up runs."""

import json

import pytest

from changelog_notes import entry, released
from conftest import KIT
from test_guard_code_ref_writes import _decide, _fill, _prepared, mcp
from test_guard_code_writers import bash

pytestmark = pytest.mark.usefixtures("_no_user_git_config")

# Fields `_shell_spelled` and `_ref_value` read as ones the shell may change.
SPELLED = ["$SHA", "${SHA}", "`git rev-parse x`", "a$(echo b)", "~x", "~", "a:~b", "{a,b}", "x{1..3}", "pre{a,{b,c}}"]
# Fields both read as the value GitHub gets.
PLAIN = ["feature", "refs/heads/prototype/x", "1234567", "a~b", "a{b}", "{a}", "a,b", "a..b", "a:b", "a=b", ""]


@pytest.mark.parametrize("v", SPELLED)
def test_a_field_the_shell_may_change_is_none(v):
    from workflow import guard

    assert guard._shell_spelled(v, assignment=True), v
    assert guard._ref_value(v) is None, v


@pytest.mark.parametrize("v", PLAIN)
def test_a_field_the_shell_leaves_is_read_as_written(v):
    from workflow import guard

    assert not guard._shell_spelled(v, assignment=True) and not guard._brace_list(v), v
    assert guard._ref_value(v) == v


def test_brace_lists_and_tildes_after_the_start():
    """`_ref_value` reads `{a}..{b}` and `{a}x,y}` as brace lists, as
    `_brace_list` does, where `_shell_spelled` doesn't (bash expands neither,
    but a ref field never needs either spelling); a tilde after a later `=` is
    read as written, and one after `:` isn't."""
    from workflow import guard

    for v in ("{a}..{b}", "{a}x,y}"):
        assert not guard._shell_spelled(v, assignment=True) and guard._brace_list(v), v
        assert guard._ref_value(v) is None, v
    assert guard._ref_value("a=~b") == "a=~b"
    assert guard._ref_value("a=b:~c") is None
    assert guard._ref_value(None) is None


# Calls (`_fill`'s templates, `{{` for a brace) with a field the shell may change, beside the `$` ones in #423's tests.
UNSURE = [
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f 'sha=`cat sha.txt`'",
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-2 -f sha=~/sha",
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-{{2,3}} -f sha={sha}",
    "gh api -X POST repos/acme/demo/git/refs -f ref=refs/heads/feature-{{2..3}} -f sha={sha}",
    "gh api -X POST repos/acme/demo/merges -f base=feature -f head=~x",
    "gh api -X POST repos/acme/demo/merges -f base=feature -f head=x:~y",
    "gh api -X POST repos/acme/demo/branches/prototype/x/rename -f new_name=feature-{{a,b}}",
]


@pytest.mark.parametrize("command", UNSURE)
def test_a_field_the_shell_may_change_is_refused_in_the_conductor(tmp_path, monkeypatch, capsys, command):
    root, proto, main = _prepared(tmp_path)
    d, why = _decide(monkeypatch, capsys, root, bash(_fill(command, proto, main)), "conductor")
    assert d == "deny" and "the conductor writes no code" in why, (command, why)


# Ref writes, each carrying the prototype's code onto another branch (`_fill`'s templates; `r1.json` and `h1.txt` are written below).
REF_WRITES = [
    "gh api -X POST repos/acme/demo/merges -f base=feature -f 'head=prototype/x=~1'",
    "gh api -X POST repos/acme/demo/merges -f base=feature -F head=@h1.txt",
    "gh api -X POST repos/acme/demo/merges -f 'base=feature=~1' -f head=prototype/x",
    "gh api -X POST repos/acme/demo/git/refs -f 'ref=refs/heads/feature=~2' -f sha={sha}",
    "gh api -X POST repos/acme/demo/branches/prototype/x/rename -f 'new_name=feature=~2'",
    "gh api -X POST repos/acme/demo/git/refs --input r1.json",
]


@pytest.mark.parametrize("who", [None, "conductor"])
@pytest.mark.parametrize("command", REF_WRITES + ["create_branch"])
def test_ref_writes_are_refused(tmp_path, monkeypatch, capsys, who, command):
    root, proto, main = _prepared(tmp_path)
    (root / "r1.json").write_text(json.dumps({"ref": "refs/heads/feature=~2", "sha": proto}))
    (root / "h1.txt").write_text("prototype/x=~1\n")
    if command == "create_branch":
        event = mcp("create_branch", owner="acme", repo="demo", branch="feature-2", from_branch="prototype/x=~1")
    else:
        event = bash(_fill(command, proto, main))
    d, why = _decide(monkeypatch, capsys, root, event, who)
    assert d == "deny" and "would put a `prototype/*` branch's code on" in why, (who, command, why)


def test_the_changelog_notes_it():
    note = entry("#1139")
    assert "`_shell_spelled`" in note and "`_ref_value`" in note, note
    assert (KIT / "VERSION").read_text().strip() == released()


# #1156: `_shell_spelled`'s `value` mode reads a value's tildes as bash does (a value: an assignment word with its first `=` gone).
VALUE_SPELLED = ["~", "~x", "~/sha", "a:~b", "a=b:~c", ":~", "$x", "{a,b}", "x{1..3}"]
VALUE_PLAIN = ["a=~b", "prototype/x=~1", "refs/heads/feature=~2", "a~b", "a=b", "a:b", "x=~:y"]


@pytest.mark.parametrize("v", VALUE_SPELLED)
def test_the_value_mode_reads_a_tilde_at_the_start_or_after_a_colon(v):
    from workflow import guard

    assert guard._shell_spelled(v, value=True), v
    assert guard._ref_value(v) is None, v


@pytest.mark.parametrize("v", VALUE_PLAIN)
def test_the_value_mode_reads_a_tilde_after_a_later_equals_as_written(v):
    from workflow import guard

    assert not guard._shell_spelled(v, value=True), v
    assert guard._ref_value(v) == v


def test_the_assignment_mode_still_reads_a_tilde_after_any_equals():
    """The push rule's config variables keep the stricter reading, so `_push_env_config` keeps `assignment=True`."""
    import inspect

    from workflow import guard

    assert guard._shell_spelled("a=~b", assignment=True) and guard._shell_spelled("x=~:y", assignment=True)
    assert "_shell_spelled(value, assignment=True)" in inspect.getsource(guard._push_env_config)


def _as_before(v):
    """The field check as #1139 left it, before it read through `_shell_spelled`: the oracle for "decides as before"."""
    import re

    from workflow import guard

    return None if re.search(r"[$`]", v) or guard._brace_list(v) or v.startswith("~") or ":~" in v else v


def test_every_field_is_read_as_before():
    """Every short value over the characters that matter reads as #1139's check read it."""
    import itertools

    from workflow import guard

    chars = "~:={},.$a"
    for n in range(5):
        for t in itertools.product(chars, repeat=n):
            v = "".join(t)
            assert guard._ref_value(v) == _as_before(v), v
    for v in SPELLED + PLAIN + VALUE_SPELLED + VALUE_PLAIN + ["{a}..{b}", "{a}x,y}", "pre{a,{b,c}}", "a{b,c}d{e,f}"]:
        assert guard._ref_value(v) == _as_before(v), v


def test_the_field_check_reads_through_shell_spelled_with_no_copy():
    import inspect

    from workflow import guard

    src = inspect.getsource(guard._ref_value)
    body = src.split('"""', 2)[2]  # the code, below its docstring
    assert "_shell_spelled(v, value=True)" in body and "_brace_list(v)" in body, src
    for copy in ("_EXPANDS", "_SHELL_EXPANDS", 'startswith("~")', "startswith('~')", '":~"', "':~'", "re.", "~"):
        assert copy not in body, (copy, src)


def test_the_architecture_page_names_the_mode():
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text()
    line = next(l for l in page.splitlines() if l.startswith("- `_shell_spelled`"))
    assert "`value`" in line and "`_ref_value`" in line and "#1156" in line, line


def test_the_changelog_notes_1156():
    note = entry("#1156")
    assert "`_shell_spelled`" in note and "`_ref_value`" in note and "`value`" in note, note
    assert (KIT / "VERSION").read_text().strip() == released()


def test_both_modes_are_said_to_read_a_value():
    """`_push_env_config` passes `_shell_spelled` a value, not a whole word: the page line, the changelog
    note and the docstring say both modes read a value, in the same words."""
    from workflow import guard

    page = (KIT / "docs/architecture/scripts--workflow.md").read_text()
    texts = {
        "page": next(l for l in page.splitlines() if l.startswith("- `_shell_spelled`")),
        "changelog": entry("#1156"),
        "docstring": " ".join(guard._shell_spelled.__doc__.split()),
    }
    for where, text in texts.items():
        assert "whole" not in text, (where, text)
        assert "a `NAME=value` word with its first `=` gone" in text, (where, text)
        assert "a tilde after any `=`" in text, (where, text)
