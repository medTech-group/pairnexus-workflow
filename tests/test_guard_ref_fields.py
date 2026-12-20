"""#1139 (found by round 3 of #423's review): how the rule for GitHub's own
ref writes reads whether the shell may change a field (`ref`, `sha`, `head`,
`base`, `new_name`) in `_ref_value`. Each field the guard's `_shell_spelled`
reads as one the shell may change, `_ref_value` reads alike; a brace list or a
tilde at the start or after `:` makes the call unsure, asked in a planning
session and refused in the conductor, and a tilde after a later `=` is read as
written. Reading the field through `_shell_spelled` itself is #1156's.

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
