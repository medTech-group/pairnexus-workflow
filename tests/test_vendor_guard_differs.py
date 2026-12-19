"""`vendor verify` says how the guard's entry differs from the kit's (#1057, #1055).
Through `workflow vendor …` (`cli.main`), in a temporary project, as vendor's
other tests do: one phrase for each difference, each value from the settings
shown escaped as JSON, in its line and in its JSON's `guard_differs`."""

import json

import pytest
from changelog_notes import entry
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import cli, vendor

SETTINGS = ".claude/settings.json"
CLI_PATH = f'"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"'
DIFFERS = "the guard's hook entry in .claude/settings.json differs from the kit's"
MATCHER = json.dumps(vendor.GUARD_MATCHER)


def _vendor(*args, project) -> int:
    return cli.main(["vendor", *args, "--project", str(project)])


def _installed(proj, kit, mattpocock) -> dict:
    assert _vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    return json.loads((proj / SETTINGS).read_text())


def _write(proj, settings: dict) -> None:
    (proj / SETTINGS).write_text(json.dumps(settings, indent=2))


def _guard_entry(settings: dict) -> dict:
    (e,) = settings["hooks"]["PreToolUse"]
    return e


def _verify(proj, capsys) -> tuple[list[str], str]:
    """verify fails, with `guard_ok` false and its differences, and its one line."""
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 1
    out = capsys.readouterr()
    r = json.loads(out.out)
    assert r["guard_ok"] is False
    (line,) = [l for l in out.err.splitlines() if DIFFERS in l]
    return r["guard_differs"], line


@pytest.mark.parametrize(
    "change,phrase",
    [
        (lambda e: e["hooks"][0].update(timeout=15), "its timeout is 15 seconds (the kit writes 30)"),
        (lambda e: e["hooks"][0].update(timeout=1), "its timeout is 1 second (the kit writes 30)"),
        (lambda e: e["hooks"][0].update(timeout="30"), 'its timeout is "30" (the kit writes 30)'),
        (lambda e: e["hooks"][0].update(timeout=True), "its timeout is true (the kit writes 30)"),
        (lambda e: e["hooks"][0].update(timeout=None), "its timeout is null (the kit writes 30)"),
        (lambda e: e["hooks"][0].pop("timeout"), "it has no timeout (the kit writes 30)"),
        (lambda e: e["hooks"][0].update(onFailure="continue"), 'its onFailure is "continue" (the kit writes "block")'),
        (lambda e: e["hooks"][0].pop("onFailure"), 'it has no onFailure (the kit writes "block")'),
        (lambda e: e["hooks"][0].update(command=f"python3 {CLI_PATH} hook guard"), "its command isn't the one this kit writes"),
        (lambda e: e["hooks"][0].update({"async": True}), 'it has "async", which the kit doesn\'t write'),
        (lambda e: e["hooks"][0].pop("type"), 'it has no "type" (the kit writes "command")'),
        (lambda e: e["hooks"][0].update(type="prompt"), 'its "type" is "prompt" (the kit writes "command")'),
        # #1055: a deleted matcher is missing, never "null".
        (lambda e: e.pop("matcher"), f"it has no matcher (the kit writes {MATCHER})"),
        (lambda e: e.update(matcher="Bash"), f'its matcher is "Bash" (the kit writes {MATCHER})'),
    ],
    ids=["timeout", "timeout-1", "timeout-text", "timeout-true", "timeout-null", "no-timeout", "onFailure",
         "no-onFailure", "command", "extra-key", "no-type", "type", "no-matcher", "matcher"],
)
def test_verify_names_each_kind_of_difference(mattpocock, kit, proj, capsys, change, phrase):
    s = _installed(proj, kit, mattpocock)
    change(_guard_entry(s))
    _write(proj, s)
    differs, line = _verify(proj, capsys)
    assert differs == [phrase]
    assert phrase in line
    assert "1 seconds" not in line
    assert "which the kit doesn't write" in phrase or "the kit writes null" not in line
    # Only a value the settings hold as null reads "null".
    if "null" not in phrase:
        assert "null" not in line
    # `vendor update` writes it back, and verify then names nothing.
    assert _vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["guard_ok"] is True and r["guard_differs"] == []


def test_a_missing_matcher_reads_as_missing_with_the_kits_matcher(mattpocock, kit, proj, capsys):
    """#1055's criterion, word for word."""
    s = _installed(proj, kit, mattpocock)
    del _guard_entry(s)["matcher"]
    _write(proj, s)
    _, line = _verify(proj, capsys)
    assert 'it has no matcher (the kit writes "Bash|Monitor|PowerShell|Edit|Write|MultiEdit|NotebookEdit|mcp__.*[Gg]it[Hh]ub.*")' in line
    assert "is null" not in line


def test_verify_names_every_difference_in_order(mattpocock, kit, proj, capsys):
    s = _installed(proj, kit, mattpocock)
    e = _guard_entry(s)
    e["matcher"] = "Bash"
    e["hooks"][0]["timeout"] = 15
    del e["hooks"][0]["onFailure"]
    e["hooks"][0]["zeta"] = 1
    e["hooks"][0]["alpha"] = 2
    _write(proj, s)
    differs, line = _verify(proj, capsys)
    assert differs == [
        f'its matcher is "Bash" (the kit writes {MATCHER})',
        "its timeout is 15 seconds (the kit writes 30)",
        'it has no onFailure (the kit writes "block")',
        'it has "alpha", which the kit doesn\'t write',
        'it has "zeta", which the kit doesn\'t write',
    ]
    assert f"{DIFFERS}: " + "; ".join(differs) + ". " in line


def test_the_line_still_says_what_update_does(mattpocock, kit, proj, capsys):
    s = _installed(proj, kit, mattpocock)
    _guard_entry(s)["hooks"][0]["timeout"] = 15
    _write(proj, s)
    _, line = _verify(proj, capsys)
    assert "`vendor update` writes the kit's guard back" in line
    assert ("if this line is still there after the update, a PreToolUse hook naming the kit's CLI stays "
            "until you remove it or move it to another event") in line


@pytest.mark.parametrize(
    "value,shown",
    [
        ("\x1b[31mblock", '"\\u001b[31mblock"'),
        ("blo\u202eck", '"blo\\u202eck"'),
        ("line\nbreak", '"line\\nbreak"'),
        ("caf\u00e9", '"caf\\u00e9"'),
    ],
    ids=["escape-sequence", "right-to-left", "newline", "accent"],
)
def test_values_from_the_settings_are_shown_escaped_as_json(mattpocock, kit, proj, capsys, value, shown):
    s = _installed(proj, kit, mattpocock)
    _guard_entry(s)["hooks"][0]["onFailure"] = value
    _guard_entry(s)["hooks"][0][value] = 1
    _write(proj, s)
    differs, line = _verify(proj, capsys)
    assert differs == [f'its onFailure is {shown} (the kit writes "block")', f"it has {shown}, which the kit doesn't write"]
    assert line.isascii() and line.isprintable()


@pytest.mark.parametrize("where", ["value", "key", "matcher"])
def test_a_huge_value_is_cut_short(mattpocock, kit, proj, capsys, where):
    huge = "x" * 100_000
    s = _installed(proj, kit, mattpocock)
    e = _guard_entry(s)
    if where == "value":
        e["hooks"][0]["onFailure"] = huge
    elif where == "key":
        e["hooks"][0][huge] = True
    else:
        e["matcher"] = huge
    _write(proj, s)
    (phrase,), line = _verify(proj, capsys)
    assert "x" * 100 not in line and "x" * 50 in phrase
    assert "…" in phrase and len(line) < 1500
    # The kit's own value is shown in full.
    if where == "matcher":
        assert phrase.endswith(f"(the kit writes {MATCHER})")


def test_a_hook_with_many_extra_keys_gives_a_short_line(mattpocock, kit, proj, capsys):
    s = _installed(proj, kit, mattpocock)
    _guard_entry(s)["hooks"][0].update({f"k{i:03}": i for i in range(500)})
    _write(proj, s)
    differs, line = _verify(proj, capsys)
    assert len(differs) == vendor.MOST_DIFFERENCES + 1
    assert differs[-1] == f"and {500 - vendor.MOST_DIFFERENCES} more differences"
    assert len(line) < 1500


def test_one_difference_past_the_cap_reads_singular(mattpocock, kit, proj, capsys):
    s = _installed(proj, kit, mattpocock)
    _guard_entry(s)["hooks"][0].update({f"k{i:03}": i for i in range(vendor.MOST_DIFFERENCES + 1)})
    _write(proj, s)
    differs, line = _verify(proj, capsys)
    assert len(differs) == vendor.MOST_DIFFERENCES + 1
    assert differs[-1] == "and 1 more difference"
    assert "1 more differences" not in line


def test_a_second_guard_hook_is_named_by_its_place(mattpocock, kit, proj, capsys):
    s = _installed(proj, kit, mattpocock)
    weak = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    weak["hooks"][0]["timeout"] = 15
    s["hooks"]["PreToolUse"].append(weak)
    _write(proj, s)
    differs, _ = _verify(proj, capsys)
    assert differs == ["hook 2 of 2 naming the kit's CLI: its timeout is 15 seconds (the kit writes 30)"]


def test_a_project_hook_naming_the_kits_cli_is_named(mattpocock, kit, proj, capsys):
    """A project's own PreToolUse hook naming the kit's CLI is taken for the
    guard (#333), so its differences are named, the command first."""
    s = _installed(proj, kit, mattpocock)
    own = {"type": "command", "command": f"./lint.sh && python3 {CLI_PATH} status"}
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [own]})
    _write(proj, s)
    differs, _ = _verify(proj, capsys)
    assert differs == [
        f"hook 2 of 2 naming the kit's CLI: its matcher is \"Bash\" (the kit writes {MATCHER})",
        "hook 2 of 2 naming the kit's CLI: its command isn't the one this kit writes",
        "hook 2 of 2 naming the kit's CLI: it has no timeout (the kit writes 30)",
        "hook 2 of 2 naming the kit's CLI: it has no onFailure (the kit writes \"block\")",
    ]


def test_a_guard_that_matches_has_no_differences(mattpocock, kit, proj, capsys):
    s = _installed(proj, kit, mattpocock)
    _guard_entry(s)["hooks"].append({"type": "command", "command": "mine.sh"})
    _write(proj, s)
    capsys.readouterr()
    assert _vendor("verify", project=proj) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["guard_ok"] is True and r["guard_differs"] == []


@pytest.mark.parametrize(
    "settings",
    [
        {},
        {"hooks": {"PreToolUse": [{"matcher": None, "hooks": [{"command": f"python3 {CLI_PATH} hook guard"}]}]}},
        {"hooks": {"PreToolUse": [{"hooks": [{"command": f"x {CLI_PATH}", "timeout": float("inf")}]}]}},
        {"hooks": {"PreToolUse": [{"matcher": vendor.GUARD_MATCHER, "hooks": [5, {"command": [vendor.HOOK_TAG]}]}]}},
        {"hooks": {"PreToolUse": [*vendor.KIT_HOOKS["PreToolUse"], *vendor.KIT_HOOKS["PreToolUse"]]}},
    ],
    ids=["none", "null-matcher", "infinite-timeout", "odd-hooks", "twice"],
)
def test_differences_are_named_exactly_when_the_guard_differs(settings):
    k = vendor.kit_hooks_in(settings)["PreToolUse"]
    differs = k.differences()
    assert (differs == []) == k.hooks_match
    for d in differs:
        assert d.isascii() and d.isprintable()


def test_a_matcher_on_an_event_the_kit_writes_none_on_is_named():
    stop = vendor.KIT_HOOKS["Stop"][0]["hooks"][0]
    k = vendor.kit_hooks_in({"hooks": {"Stop": [{"matcher": "x", "hooks": [stop]}]}})["Stop"]
    assert k.differences() == ['it has the matcher "x", which the kit doesn\'t write']


def test_a_kit_hook_on_an_event_the_kit_writes_no_hook_on_is_named():
    stop = vendor.KIT_HOOKS["Stop"][0]["hooks"][0]
    k = vendor.kit_hooks_in({"hooks": {"PostToolUse": [{"hooks": [stop]}]}})["PostToolUse"]
    assert k.unknown
    assert k.differences() == ['the kit writes no hook on "PostToolUse"']


def test_the_changelog_note_says_how_verify_words_a_difference():
    note = entry("#1057")
    assert "#1055" in note
    assert "guard_differs" in note
    assert "it has no matcher" in note
    # `vendor verify` has no `--json`: it always prints its JSON on stdout.
    assert "--json" not in note
    assert "`guard_differs` is new in `vendor verify`'s JSON output (on stdout)" in note
