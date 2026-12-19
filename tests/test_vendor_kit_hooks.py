"""Vendoring checks the guard's hook entry in full and needs no `git` (#333).
Through `workflow vendor …` (`cli.main`), in a temporary project."""

import json

import pytest
from changelog_notes import entry, released_log, since_0110, updating
from conftest import run_vendor, stub_git
from kit_text import _hooks_lines, _read
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import vendor

SETTINGS = ".claude/settings.json"
CLI_PATH = f'"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"'


def _settings(project) -> dict:
    return json.loads((project / SETTINGS).read_text())


def _write_settings(project, settings: dict) -> None:
    (project / SETTINGS).write_text(json.dumps(settings, indent=2))


def _kit_entries(settings: dict) -> dict:
    return {
        ev: [e for e in entries if any(vendor._is_kit_hook(h) for h in e["hooks"])]
        for ev, entries in settings["hooks"].items()
        if any(vendor._is_kit_hook(h) for e in entries for h in e["hooks"])
    }


# ---------- `vendor verify` compares the guard's entry in full ----------


def _guard(settings: dict) -> dict:
    (entry,) = _kit_entries(settings)["PreToolUse"]
    (hook,) = entry["hooks"]
    return hook


DIFFERS = "the guard's hook entry in .claude/settings.json differs from the kit's"
# What verify's line says `vendor update` does with each PreToolUse hook it
# reaches (#1056). It says nothing of which hooks the update takes out, so it
# is true whatever a hook's name.
_GUARD = vendor.KIT_HOOKS["PreToolUse"][0]["hooks"][0]["command"]
WRITTEN_BACK = "`vendor update` writes the kit's guard back"
STAYS = (
    "if this line is still there after the update, a PreToolUse hook naming the kit's CLI stays "
    "until you remove it or move it to another event"
)


def _fails_plainly(proj, capsys) -> str:
    """verify exits 1 with the one plain line, and `guard_ok` false in its JSON."""
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 1
    out = capsys.readouterr()
    assert json.loads(out.out)["guard_ok"] is False
    (line,) = [l for l in out.err.splitlines() if DIFFERS in l]
    # It says what `vendor update` writes back and what it keeps, so it holds
    # after an update too (#1056).
    assert "run `vendor update`" not in line
    assert WRITTEN_BACK in line and STAYS in line
    assert "hook's name" not in line
    return out.err


@pytest.mark.parametrize(
    "change",
    [
        lambda h: h.update(timeout=15),
        lambda h: h.pop("timeout"),
        lambda h: h.update(onFailure="continue"),
        lambda h: h.pop("onFailure"),
        lambda h: h.update(command=f"python3 {CLI_PATH} hook guard"),
        lambda h: h.update(timeout="30"),
        lambda h: h.update({"async": True}),
        lambda h: h.pop("type"),
        lambda h: h.update(type="prompt"),
    ],
)
def test_verify_reports_a_guard_entry_that_differs(mattpocock, kit, proj, capsys, change):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    change(_guard(s))
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)
    # `vendor update` writes it back as the kit does, and verify passes.
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 0
    assert json.loads(capsys.readouterr().out)["guard_ok"] is True


def test_verify_reports_a_guard_matcher_that_differs(mattpocock, kit, proj, capsys):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    _kit_entries(s)["PreToolUse"][0]["matcher"] = "Bash"
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)


def test_verify_passes_a_guard_that_matches(mattpocock, kit, proj, capsys):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    # The project's own hook beside the guard, in its entry, takes nothing from it.
    s = _settings(proj)
    _kit_entries(s)["PreToolUse"][0]["hooks"].append({"type": "command", "command": "mine.sh"})
    _write_settings(proj, s)
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 0
    r = json.loads(capsys.readouterr().out)
    assert r["hooks_ok"] and r["guard_ok"] is True


def test_verify_reports_a_weaker_second_guard(mattpocock, kit, proj, capsys):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    weak = json.loads(json.dumps(vendor.KIT_HOOKS["PreToolUse"][0]))
    del weak["hooks"][0]["onFailure"]
    s["hooks"]["PreToolUse"].append(weak)
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)


@pytest.mark.parametrize("beside_the_guard", [False, True])
def test_verify_reports_a_pretooluse_hook_naming_the_kits_cli_and_update_keeps_it(mattpocock, kit, proj, capsys, beside_the_guard):
    """A project's own PreToolUse hook whose command names the kit's CLI, in an
    entry of its own or beside the guard in its entry, with the kit's guard as
    the kit writes it: verify takes it for the guard and fails, and since
    #1056 `vendor update` keeps it, so verify fails until it is removed."""
    own = {"type": "command", "command": f"./lint.sh && python3 {CLI_PATH} status"}
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    if beside_the_guard:
        s["hooks"]["PreToolUse"][0]["hooks"].append(own)
    else:
        s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [own]})
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert [h for e in after["hooks"]["PreToolUse"] for h in e["hooks"] if h == own] == [own]
    assert _kit_entries(after)["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
    _fails_plainly(proj, capsys)


def test_verify_fails_on_a_guard_replaced_by_a_project_hook_naming_the_kits_cli(mattpocock, kit, proj, capsys):
    """The other side: a guard replaced by a project hook that names the kit's
    CLI still fails, taken for the guard; the update writes the kit's guard
    beside it and keeps the project's hook, so verify fails until it is
    removed."""
    own = {"matcher": "Bash", "hooks": [{"type": "command", "command": f"./lint.sh && python3 {CLI_PATH} status"}]}
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PreToolUse"] = [own]
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    assert _settings(proj)["hooks"]["PreToolUse"] == [own, *vendor.KIT_HOOKS["PreToolUse"]]
    _fails_plainly(proj, capsys)


@pytest.mark.parametrize(
    "command",
    [
        vendor.hook_command("gate"),
        vendor.KIT_HOOKS["PreToolUse"][0]["hooks"][0]["command"].replace("hook guard", "hook gate"),
        f"python3 {CLI_PATH} hook context",
    ],
    ids=["gate", "guard-renamed", "context"],
)
def test_verify_reports_a_kit_written_pretooluse_hook_under_another_name_and_update_replaces_it(
        mattpocock, kit, proj, capsys, command):
    """A PreToolUse hook whose command a kit version wrote, under a hook name
    that isn't the guard's: verify takes it for the guard and fails, and its
    line is true for it, since `vendor update` replaces it, as every hook a
    kit version wrote, so verify then passes."""
    assert vendor._is_kit_hook({"command": command})
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": [{"type": "command", "command": command, "timeout": 15}]})
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    assert _settings(proj)["hooks"]["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 0
    assert json.loads(capsys.readouterr().out)["guard_ok"] is True


@pytest.mark.parametrize(
    "edit,replaced",
    [
        # The kit's guard with its matcher, timeout or onFailure edited.
        (lambda s: _guard(s).update(timeout=15), True),
        (lambda s: _guard(s).pop("onFailure"), True),
        (lambda s: _kit_entries(s)["PreToolUse"][0].update(matcher="Bash"), True),
        # A command a kit version wrote, under another hook's name.
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook gate")), True),
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook guard-debug")), True),
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook gaurd")), True),
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook guard_2")), True),
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook guard.v2")), True),
        (lambda s: _guard(s).update(command=vendor.hook_command("gate"), timeout=5), True),
        # Any other hook naming the kit's CLI: a name past the run, a letter
        # outside ASCII, a project's own step.
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook gu@rd")), False),
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook gärd")), False),
        (lambda s: _guard(s).update(command=_GUARD.replace(" hook guard", " hook guard²")), False),
        (lambda s: _guard(s).update(command=f"./lint.sh && python3 {CLI_PATH} status"), False),
    ],
    ids=[
        "timeout", "onFailure", "matcher", "gate", "guard-debug", "gaurd", "guard_2", "guard.v2", "stops-gate",
        "past-the-run", "non-ascii-letter", "superscript", "own-step",
    ],
)
def test_verify_s_line_is_true_for_each_hook_it_reaches(mattpocock, kit, proj, capsys, edit, replaced):
    """Verify's line says, for each PreToolUse hook it fails on, what `vendor
    update` does with it (`merge_hooks`, `_is_kit_hook`): a hook whose command
    a kit version wrote, its hook's name aside, is taken out and the kit's
    guard written back, so verify passes; any other naming the kit's CLI
    stays, and verify fails until it is moved to another event."""
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    edit(s)
    (entry,) = s["hooks"]["PreToolUse"]
    assert vendor._is_kit_hook(entry["hooks"][0]) is replaced
    _write_settings(proj, s)
    line = _fails_plainly(proj, capsys)
    assert WRITTEN_BACK in line and STAYS in line
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    if replaced:
        assert after["hooks"]["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
        capsys.readouterr()
        assert run_vendor("verify", project=proj) == 0
        return
    assert after["hooks"]["PreToolUse"] == [entry, *vendor.KIT_HOOKS["PreToolUse"]]
    _fails_plainly(proj, capsys)
    after["hooks"]["PreToolUse"].remove(entry)
    after["hooks"]["Stop"].append({"hooks": entry["hooks"]})
    _write_settings(proj, after)
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 0


def test_the_changelog_note_leaves_which_hooks_are_the_kits_to_1056():
    line = updating("#333")
    assert "takes it for the guard" not in line
    assert "Which other hooks are the kit's is #1056's note" in line


def test_install_md_says_a_hand_edited_guard_is_reported():
    line = _hooks_lines()["install.md"]
    assert "every hook whose command names the kit's CLI (`.claude/workflow/bin/workflow.py`) is taken for the guard" in line
    assert "a hand-edited guard, a second one beside the kit's or a hook of the project's own" in line
    assert "`vendor verify` fails on any that isn't the kit's guard as the kit writes it, and `vendor update` keeps it" in line
    assert "Remove any other by hand, or move it to another event" in line
    # A kit hook edited by hand is kept only when no kit version wrote its
    # command: the guard cut down is replaced, `hook gärd` is kept.
    assert "and so is a kit hook edited by hand into a command no kit version wrote (`hook gärd` among them), which then runs beside the kit's" in line
    assert "other than in its hook's name" not in line
    assert not vendor._is_kit_hook({"command": vendor.hook_command("guard").replace(" hook guard", " hook gärd")})
    assert vendor._is_kit_hook({"command": _CUT_DOWN})
    assert f"unless its command is {KIT_WROTE}, such as `{_CUT_DOWN}`: {REPLACED}" in line


def test_verify_reports_on_an_entry_whose_hooks_isnt_a_list(mattpocock, kit, proj, capsys):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PreToolUse"].append({"matcher": "Bash", "hooks": 5})
    _write_settings(proj, s)
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 0
    out = capsys.readouterr()
    assert "Traceback" not in out.err
    assert json.loads(out.out)["guard_ok"] is True


def test_verify_prints_no_raw_value_from_the_settings(mattpocock, kit, proj, capsys):
    """Since #1057 the line names the value, escaped as JSON: never raw."""
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    _guard(s)["onFailure"] = "\x1b[2Jblock"
    _write_settings(proj, s)
    err = _fails_plainly(proj, capsys)
    assert "\x1b" not in err and '"\\u001b[2Jblock"' in err


# ---------- an edited guard entry, as #333's changelog note says ----------


@pytest.mark.parametrize(
    "edit",
    [
        lambda h: h.update(command="true; " + h["command"], onFailure="continue"),
        lambda h: h.update(command=h["command"] + " 2>>guard.log"),
    ],
)
def test_update_keeps_a_guard_command_edited_by_hand_and_verify_reports_it(mattpocock, kit, proj, capsys, edit):
    """An edited guard entry whose command still names the kit's CLI: verify
    fails; since #1056 the update keeps it, as a hook of the project's, and
    writes the kit's entry beside it, so verify fails until it is removed."""
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    guard = _guard(s)
    edit(guard)
    edited = guard["command"]
    _write_settings(proj, s)
    _fails_plainly(proj, capsys)
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert after["hooks"]["PreToolUse"] == [*s["hooks"]["PreToolUse"], *vendor.KIT_HOOKS["PreToolUse"]]
    assert after["hooks"]["PreToolUse"][0]["hooks"][0]["command"] == edited
    _fails_plainly(proj, capsys)


def test_update_keeps_a_guard_command_edited_not_to_run_the_kits_cli(mattpocock, kit, proj, capsys):
    """A guard command edited so it no longer runs the kit's CLI is the
    project's own hook: verify fails with no guard, and update keeps it beside
    the kit's guard."""
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    (entry,) = s["hooks"]["PreToolUse"]
    entry["hooks"][0]["command"] = "./scripts/my-guard.sh"
    _write_settings(proj, s)
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 1
    assert "the kit's hooks aren't all in .claude/settings.json" in capsys.readouterr().err
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    assert entry in after["hooks"]["PreToolUse"]
    assert _kit_entries(after)["PreToolUse"] == vendor.KIT_HOOKS["PreToolUse"]
    capsys.readouterr()
    assert run_vendor("verify", project=proj) == 0


def test_the_changelog_note_says_what_verify_s_line_gives_as_the_fix():
    note = entry("#333")
    (verify,) = [l for l in note.splitlines() if l.startswith("- **`vendor verify`**")]
    assert "with `vendor update` as the fix" not in verify
    # It says what verify's line says (#1056), in the same words but for its
    # backticks, and so nothing of which hooks the update takes out.
    assert "no kit version wrote" not in verify
    assert "hook's name" not in verify
    plain = verify.replace("`", "")
    assert f"{WRITTEN_BACK}; {STAYS}".replace("`", "") in plain


def test_the_changelog_note_says_what_update_does_to_an_edited_guard_entry():
    line = updating("#333")
    assert "`vendor update` writes the kit's guard entry back over one whose matcher, `timeout` or `onFailure` was edited" in line
    assert "fails on such an edit until then" in line
    assert "nothing to do" not in line
    assert "the update keeps it beside the kit's guard, and verify fails on it until you remove it" in line
    assert "no longer names the kit's CLI is a hook of the project's own: update keeps it" in line


# The guard edited down to a command a kit version wrote, as
# `test_verify_reports_a_guard_entry_that_differs` edits it: `vendor update`
# writes the kit's guard back over it, and verify then passes (#1085).
_CUT_DOWN = f"python3 {CLI_PATH} hook guard"
# The exception, in the words every line that gives it uses (#1085, #1086):
# a hook whose command a kit version wrote, under a hook name `_HOOK_NAME`
# takes out, is replaced by the update.
KIT_WROTE = "one a kit version wrote (under any hook name of ASCII letters, digits, `.`, `_` or `-`)"
REPLACED = "the update replaces that one, and verify no longer fails on it"


@pytest.mark.parametrize("where", ["install.md", "#1056's note", "vendor.verify"])
def test_each_line_that_says_the_update_keeps_a_hook_gives_the_exception(where):
    """install.md's hooks line, #1056's note's opening paragraph and the
    architecture page's `vendor.verify` line say the update keeps a
    `PreToolUse` hook naming the kit's CLI that isn't the kit's guard, except
    one whose command a kit version wrote, under a hook name `_HOOK_NAME`
    takes out, which it replaces (#1086), in #1085's words."""
    line = _hooks_lines()[where]
    assert f"unless its command is {KIT_WROTE}, such as `{_CUT_DOWN}`: {REPLACED}" in line
    assert "whatever its hook's name" not in line
    assert vendor._is_kit_hook({"command": _CUT_DOWN})
    assert vendor._HOOK_NAME.pattern.endswith("[A-Za-z0-9_.-]+")

# Each line's own words for the rule the exception is to: a hand-edited guard
# is kept beside the kit's, and verify fails on it until it is removed.
_KEPT_AND_REPORTED = {
    "#333": "the update keeps it beside the kit's guard, and verify fails on it until you remove it",
    "#1056": (
        "the update now keeps it beside the kit's own, where it used to replace it, and both run; "
        "`vendor verify` fails on an edited guard until you do"
    ),
}


@pytest.mark.parametrize("ticket", ["#333", "#1056"])
def test_the_updating_lines_say_the_update_replaces_a_command_a_kit_version_wrote(ticket):
    """#333's and #1056's "For projects updating" lines say a hand-edited
    guard is kept and reported, except one whose command is one a kit version
    wrote, under a hook name `_command_hash` takes out, which the update
    replaces (`_is_kit_hook`, `merge_hooks`), so verify no longer fails on it."""
    line = updating(ticket)
    assert _KEPT_AND_REPORTED[ticket] in line
    assert "is one a kit version wrote (under any hook name of ASCII letters, digits, `.`, `_` or `-`)" in line
    assert f"`{_CUT_DOWN}`" in line
    assert "the update replaces that one, and verify no longer fails on it" in line
    # What the lines say still holds: the example is a command a kit version
    # wrote, and the hook names they give are the ones it takes out.
    assert vendor._is_kit_hook({"command": _CUT_DOWN})
    assert vendor._HOOK_NAME.pattern.endswith("[A-Za-z0-9_.-]+")


def test_the_changelog_note_says_the_docs_give_the_exception():
    """#1086's note, under "## Unreleased", says which lines now give the
    exception and that nothing else changes."""
    note = entry("#1086")
    assert "## Unreleased" in _read("CHANGELOG.md").split(note)[0]
    assert "one a kit version wrote (under any hook name of ASCII letters, digits, `.`, `_` or `-`" in note
    # Notes run newest first, so #1056's is below this one, before and after a release.
    assert "#1056's note below" in note and "#1056's note above" not in note
    for log in (_read("CHANGELOG.md"), released_log(text=_read("CHANGELOG.md"))):
        notes = since_0110(log)
        assert notes.index(entry("#1086", notes)) < notes.index(entry("#1056", notes))
    line = updating("#1086")
    assert "nothing to do" in line and "`VERSION` is unchanged" in line
    assert "tests/test_vendor_kit_hooks.py" in line


def test_the_updating_lines_come_from_the_shared_helper():
    """A note's one "For projects updating" line is read by `updating` in
    `changelog_notes.py`, listed on its architecture page, never picked out
    here by hand (the architecture's "Reuse, not copies", #1085)."""
    import inspect

    import changelog_notes

    notes = "**A note** (#7).\n- **For projects updating:** do this.\n- Other.\n\n**Next** (#8).\n- Other.\n\n**Last** (#9).\n"
    assert changelog_notes.updating("#7", notes) == "- **For projects updating:** do this."
    with pytest.raises(ValueError):
        changelog_notes.updating("#8", notes)
    two = "**Two** (#5).\n- **For projects updating:** a.\n- **For projects updating:** b.\n\n**End** (#6).\n"
    with pytest.raises(ValueError):
        changelog_notes.updating("#5", two)
    source = inspect.getsource(test_the_updating_lines_say_the_update_replaces_a_command_a_kit_version_wrote)
    assert "updating(ticket)" in source and "splitlines()" not in source, source
    page = _read("docs/architecture/tests.md")
    assert "- `updating`: in `changelog_notes.py`" in page


def test_the_hooks_lines_come_from_the_shared_helper(monkeypatch):
    """install.md's hooks line, #1056's note's opening paragraph and the
    architecture page's `vendor.verify` and `vendor._is_kit_hook` lines are
    read by `_hooks_lines` in `kit_text.py`, listed on its architecture page,
    never picked out by hand in the hooks tests (the architecture's "Reuse,
    not copies")."""
    import inspect

    import kit_text
    import test_vendor_project_hooks

    lines = kit_text._hooks_lines()
    assert set(lines) == {"install.md", "#1056's note", "vendor.verify", "vendor._is_kit_hook"}
    assert lines["install.md"].startswith("- The hooks:")
    assert lines["#1056's note"] == entry("#1056").split("\n\n")[0]
    assert lines["vendor.verify"].startswith("- `vendor.verify`:")
    assert lines["vendor._is_kit_hook"].startswith("- `vendor._is_kit_hook`:")
    for module in (inspect.getmodule(test_the_hooks_lines_come_from_the_shared_helper), test_vendor_project_hooks):
        source = inspect.getsource(module)
        for by_hand in ("if l.startswith(" + '"- The hooks:")', 'split("\\n\\n")[:1]', "def " + "_the_hooks_lines"):
            assert by_hand not in source, (module.__name__, by_hand)
    # A file with two such lines is refused, as the hand-picked `(line,) =` was.
    read = kit_text._read
    monkeypatch.setattr(kit_text, "_read", lambda rel: read(rel) + ("\n- The hooks: again." if rel == "docs/install.md" else ""))
    with pytest.raises(AssertionError):
        kit_text._hooks_lines()
    assert "- `_hooks_lines`: in `kit_text.py`" in _read("docs/architecture/tests.md")


def test_update_keeps_a_project_hook_whose_command_calls_the_kits_cli(mattpocock, kit, proj):
    """What doctor's `kit.hooks` fix line says the update does (#1056): a
    project's own hook whose command calls the kit's CLI stays, beside the
    guard or in an entry of its own; the kit's entries are written as this kit
    writes them."""
    own = {"type": "command", "command": f"./lint.sh && python3 {CLI_PATH} status"}
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    s = _settings(proj)
    s["hooks"]["PreToolUse"][0]["hooks"].append(own)
    s["hooks"]["Stop"].append({"hooks": [own]})
    _write_settings(proj, s)
    assert run_vendor("update", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    after = _settings(proj)
    guard_entry = {**vendor.KIT_HOOKS["PreToolUse"][0], "hooks": [own]}
    assert after["hooks"]["PreToolUse"] == [guard_entry, *vendor.KIT_HOOKS["PreToolUse"]]
    assert after["hooks"]["Stop"] == [{"hooks": [own]}, *vendor.KIT_HOOKS["Stop"]]
    assert {ev: after["hooks"][ev] for ev in ("UserPromptSubmit", "SessionStart")} == {
        ev: vendor.KIT_HOOKS[ev] for ev in ("UserPromptSubmit", "SessionStart")
    }


# ---------- `vendor install` without `git` ----------


@pytest.fixture
def no_git(tmp_path, monkeypatch):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))


def test_install_without_git_records_the_commit_as_unknown(kit, proj, capsys, no_git):
    assert run_vendor("install", "--kit", str(kit), "--no-mattpocock", project=proj) == 0
    out = capsys.readouterr()
    assert "Traceback" not in out.err
    lock = json.loads((proj / vendor.LOCK).read_text())
    assert lock["kit_sha"] is None
    assert run_vendor("update", "--kit", str(kit), "--no-mattpocock", project=proj) == 0
    assert run_vendor("verify", project=proj) == 0


@pytest.fixture
def hung_git(tmp_path, monkeypatch):
    """A `git` first on the PATH that never answers, and a short wait for it."""
    monkeypatch.setenv("PATH", stub_git(tmp_path, "exec sleep 30"))
    monkeypatch.setattr(vendor, "GIT_TIMEOUT", 0.2)


def test_install_with_a_hung_git_records_the_commit_as_unknown(kit, proj, capsys, hung_git):
    assert run_vendor("install", "--kit", str(kit), "--no-mattpocock", project=proj) == 0
    assert "Traceback" not in capsys.readouterr().err
    assert json.loads((proj / vendor.LOCK).read_text())["kit_sha"] is None


def test_install_without_git_with_mattpocock_warns_in_one_line(mattpocock, kit, proj, capsys, no_git):
    assert run_vendor("install", "--kit", str(kit), "--mattpocock", str(mattpocock), project=proj) == 0
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert len([l for l in err.splitlines() if "mattpocock checkout" in l]) == 1
    assert json.loads((proj / vendor.LOCK).read_text())["mattpocock_sha"] is None
