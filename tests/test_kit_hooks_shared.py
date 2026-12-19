"""One helper for the kit's hook entries and how they differ from `KIT_HOOKS`
(#1052): `vendor.kit_hooks_in`. `vendor verify` (`hooks_ok`, `guard_ok`) and
doctor's `kit.hooks` line both read through it."""

import copy
import json
from pathlib import Path

from changelog_notes import entry
from test_vendor_evidence import kit, mattpocock, proj  # noqa: F401  (fixtures)

from workflow import cli, doctor, vendor

KIT = Path(__file__).resolve().parents[1]
CLI_PATH = f'"$CLAUDE_PROJECT_DIR/{vendor.HOOK_TAG}"'


def _settings() -> dict:
    return {"hooks": copy.deepcopy(vendor.KIT_HOOKS)}


def _guard(s: dict) -> dict:
    return s["hooks"]["PreToolUse"][0]["hooks"][0]


MINE = {"type": "command", "command": "mine.sh"}


# ---------- the helper ----------


def test_the_kits_own_hooks_match_on_every_event():
    got = vendor.kit_hooks_in(_settings())
    assert list(got) == list(vendor.KIT_HOOKS)
    for event, h in got.items():
        assert h.event == event
        assert h.entries == vendor.KIT_HOOKS[event] and h.want == vendor.KIT_HOOKS[event]
        assert not (h.missing or h.unknown or h.shared)
        assert h.same and h.hooks_match


def test_an_event_with_no_kit_hook_is_missing():
    s = _settings()
    s["hooks"]["Stop"] = [{"hooks": [MINE]}]  # the project's own hook only
    got = vendor.kit_hooks_in(s)
    assert got["Stop"].missing and got["Stop"].entries == []
    assert not got["Stop"].same
    assert got["Stop"].hooks_match  # no kit hook there to differ


def test_settings_with_no_hooks_or_not_an_object_miss_every_event():
    for s in ({}, {"hooks": "x"}, {"hooks": {"Stop": "x", "PreToolUse": [1, {"hooks": "y"}]}}, [], None):
        got = vendor.kit_hooks_in(s)
        assert list(got) == list(vendor.KIT_HOOKS)
        assert all(h.missing for h in got.values())


def test_a_kit_hook_on_an_event_the_kit_doesnt_write_comes_after_the_kits_own():
    s = _settings()
    s["hooks"]["Notification"] = [{"hooks": [{"type": "command", "command": f"python3 {CLI_PATH} x"}]}]
    s["hooks"]["Another"] = [{"hooks": [MINE]}]  # no kit hook: not listed
    got = vendor.kit_hooks_in(s)
    assert list(got) == [*vendor.KIT_HOOKS, "Notification"]
    n = got["Notification"]
    assert n.unknown and n.want is None and not n.missing and not n.same and not n.hooks_match


def test_a_project_hook_in_the_kits_entry_shares_it_but_the_hooks_still_match():
    s = _settings()
    s["hooks"]["PreToolUse"][0]["hooks"].append(MINE)
    g = vendor.kit_hooks_in(s)["PreToolUse"]
    assert g.shared and not g.same
    assert g.hooks_match  # the project's own hook beside the guard is left out


def test_a_changed_field_or_matcher_differs_in_both_comparisons():
    for change in (
        lambda s: _guard(s).__setitem__("timeout", 5),
        lambda s: _guard(s).pop("onFailure"),
        lambda s: s["hooks"]["PreToolUse"][0].__setitem__("matcher", "Bash"),
        lambda s: s["hooks"]["PreToolUse"][0].pop("matcher"),
        lambda s: _guard(s).__setitem__("command", _guard(s)["command"] + " --x"),
    ):
        s = _settings()
        change(s)
        g = vendor.kit_hooks_in(s)["PreToolUse"]
        assert not g.same and not g.hooks_match and not g.shared and not g.missing


def test_the_kits_entry_written_twice_differs_but_its_hooks_match():
    s = _settings()
    s["hooks"]["PreToolUse"].append(copy.deepcopy(vendor.KIT_HOOKS["PreToolUse"][0]))
    g = vendor.kit_hooks_in(s)["PreToolUse"]
    assert len(g.entries) == 2 and not g.same and g.hooks_match


def test_the_entries_are_the_settings_own_and_leave_the_projects_other_entries_out():
    s = _settings()
    s["hooks"]["PreToolUse"].insert(0, {"matcher": "Bash", "hooks": [MINE]})
    g = vendor.kit_hooks_in(s)["PreToolUse"]
    assert g.entries == vendor.KIT_HOOKS["PreToolUse"] and g.same


# ---------- verify and doctor read through it ----------


def _install(kit, mattpocock, proj):  # noqa: F811
    assert cli.main(["vendor", "install", "--kit", str(kit), "--mattpocock", str(mattpocock), "--project", str(proj)]) == 0


def test_verify_and_doctor_both_read_through_the_helper(mattpocock, kit, proj, monkeypatch):  # noqa: F811
    _install(kit, mattpocock, proj)
    calls = []
    real = vendor.kit_hooks_in

    def spy(settings):
        calls.append(settings)
        return real(settings)

    monkeypatch.setattr(vendor, "kit_hooks_in", spy)
    r = vendor.verify(proj)
    assert r["hooks_ok"] and r["guard_ok"] and calls
    calls.clear()
    assert doctor._hook_differences(_settings()) == [] and calls


def test_neither_keeps_its_own_walk_or_comparison():
    for gone in ("_guard_ok",):
        assert not hasattr(vendor, gone)
    for gone in ("_kit_entries", "_is_kit"):
        assert not hasattr(doctor, gone)


def test_verify_takes_hooks_ok_and_guard_ok_from_the_helper(mattpocock, kit, proj, monkeypatch):  # noqa: F811
    """A result the helper gives decides both, whatever the settings hold."""
    _install(kit, mattpocock, proj)
    settings = json.loads((proj / ".claude/settings.json").read_text())
    got = vendor.kit_hooks_in(settings)
    stop = got["Stop"]
    pre = got["PreToolUse"]
    faked = {**got,
             "Stop": vendor.KitHooks(stop.event, [], stop.want),
             "PreToolUse": vendor.KitHooks(pre.event, [{"hooks": [{"command": vendor.HOOK_TAG}]}], pre.want)}
    monkeypatch.setattr(vendor, "kit_hooks_in", lambda s: faked)
    r = vendor.verify(proj)
    assert r["hooks_ok"] is False and r["guard_ok"] is False


# ---------- the docs ----------


def test_the_architecture_page_lists_the_helper():
    page = (KIT / "docs/architecture/scripts--workflow.md").read_text()
    helpers = page.split("\n## Helpers\n", 1)[1].split("\n## ", 1)[0]
    (line,) = [l for l in helpers.splitlines() if l.startswith("- `kit_hooks_in`")]
    assert "vendor.py" in line and "doctor" in line and "verify" in line


def test_the_changelog_has_a_note():
    note = entry("#1052")
    assert "kit_hooks_in" in note and "VERSION` is unchanged" in note
